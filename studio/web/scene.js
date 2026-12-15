/* Sims 2 Tracker Studio: Scene, the full-window part (plan step 2). Loaded by shell.js the first time Scene opens.
   Everything in a scene lives in one scene object (S.scene), which is what's saved, autosaved and opened again:
     {v: 1, name, hood, sims: [{guid, name, stance, with, expr, hands, seat, place, pose, hidden, locked}],
      items: [{key, label, place, hidden, locked}], camera: {yaw, pitch, zoom, lift, pan}, backdrop, pair, couple}
   (studio/studio_server.py check_scene is the same layout). Each Sim's pose lives in its skeleton while Scene is
   open (S.actors[i].sk) and is written into the scene object when it's saved.
   It draws with Studio's own WebGL 2 view (s3view.js, drawn as the tracker's f3dView draws) and asks the tracker's own routes for Sims, interactions and
   furniture, the same ones the Photo studio uses (face3d.py: studio skeletons, pair_frames, game furniture).
   Undo and Redo keep only what each change touched (one Sim, the furniture, the background), 200 steps. */
"use strict";
(() => {
  const M = window.S3, deg = M.deg;
  const LIMBS = {l_hand: ["l_upperarm", "l_forearm", "l_hand"], r_hand: ["r_upperarm", "r_forearm", "r_hand"],
                 l_foot: ["l_thigh", "l_calf", "l_foot"], r_foot: ["r_thigh", "r_calf", "r_foot"]};
  const FINGERS = {thumb: ["thumb0", "thumb1", "thumb2"], index: ["index0", "index1"], mid: ["mid0", "mid1"], pinky: ["pinky0", "pinky1"]};
  const HANDLES = {
    main: [["head", "Head: drag to turn or nod it"], ["l_hand", "Hand: drag to move the arm"], ["r_hand", "Hand: drag to move the arm"],
           ["l_foot", "Foot: drag to move the leg"], ["r_foot", "Foot: drag to move the leg"]],
    body: [["spine2", "Chest: drag to lean or twist"], ["pelvis", "Hips: drag to crouch or shift (the feet stay put)"],
           ["l_clavicle", "Shoulder: drag to shrug"], ["r_clavicle", "Shoulder: drag to shrug"],
           ["l_forearm", "Elbow: drag sideways to swing it"], ["r_forearm", "Elbow: drag sideways to swing it"],
           ["l_calf", "Knee: drag sideways to swing it"], ["r_calf", "Knee: drag sideways to swing it"]],
    swivel: ["l", "r"].flatMap(s => [[s + "_forearm", "Elbow: drag sideways to swing it out or in"], [s + "_calf", "Knee: drag sideways to swing it out or in"]]),
    fingers: ["l", "r"].flatMap(s => [[s + "_thumb2", "Thumb: drag down to curl, sideways to swing"], [s + "_index1", "Index finger: drag down to curl, sideways to spread"],
           [s + "_mid1", "Middle and ring fingers: drag down to curl, sideways to spread"], [s + "_pinky1", "Little finger: drag down to curl, sideways to spread"]])};
  const POINTS = [["main", "Head, hands and feet"], ["body", "Whole body"], ["fingers", "Fingers"], ["joints", "Every joint"]];
  // (step 3) every joint that can be turned on its own, in plain words, with its handle's place
  const JOINTS = [["neck", "Neck"], ["head", "Head"], ["spine0", "Lower back"], ["spine1", "Middle of the back"], ["spine2", "Upper back"],
    ...["l", "r"].flatMap(s => { const side = s === "l" ? "Left" : "Right"; return [[s + "_clavicle", `${side} collarbone`], [s + "_upperarm", `${side} shoulder`],
      [s + "_forearm", `${side} elbow`], [s + "_wrist", `${side} forearm twist`], [s + "_hand", `${side} wrist`], [s + "_thigh", `${side} hip`], [s + "_calf", `${side} knee`],
      [s + "_foot", `${side} ankle`], [s + "_toe", `${side} toes`]]; })];
  // (G4) a pet's: its own skeleton's bones (face3d's pet skeletons: front legs as arms, back legs with a knee)
  const PET_HANDLES = [["head", "Head: drag to turn or nod it"], ["l_hand", "Front paw: drag to move the leg"], ["r_hand", "Front paw: drag to move the leg"],
                       ["l_foot", "Back paw: drag to move the leg"], ["r_foot", "Back paw: drag to move the leg"]];
  // (0.36) a pet's back leg has three bones above the paw (thigh, knee, calf): the knee and calf bend to reach (a
  // two-bone reach from the thigh missed by 15 cm); since 1.04 (part D) the thigh swings first, so the whole leg
  // moves from the hip as a drag swings it, and the paw still lands exactly
  const limbOf = (a, n) => isPet(a) && /^[lr]_foot$/.test(n) && a.sk?.at[n[0] + "_knee"] !== undefined ? [[n[0] + "_thigh", n[0] + "_knee"], n[0] + "_calf", n] : LIMBS[n];
  const PET_JOINTS = [["neck0", "Neck"], ["neck1", "Top of the neck"], ["head", "Head"], ["jaw", "Jaw"], ["spine0", "Lower back"], ["spine1", "Middle of the back"],
    ["spine2", "Shoulders"], ["tail0", "Base of the tail"], ["tail2", "Middle of the tail"], ["tail4", "End of the tail"],
    ...["l", "r"].flatMap(s => { const side = s === "l" ? "Left" : "Right"; return [[s + "_upear0", `${side} ear`], [s + "_flopear0", `${side} ear`],
      [s + "_upperarm", `${side} shoulder`], [s + "_forearm", `${side} front leg`], [s + "_hand", `${side} front paw`],
      [s + "_thigh", `${side} hip`], [s + "_calf", `${side} back leg`], [s + "_foot", `${side} back paw`]]; })];
  const JOINTS_BY_NAME = Object.fromEntries(JOINTS), PET_JOINT_NAME = Object.fromEntries(PET_JOINTS);
  const isPet = a => !!a?.sim?.species;
  // (step 5) one of two Sims' possible children (rec.kid: the Babies roll and which face, "k<n>" or "t<n>" for a
  // twin), fetched through the tracker's child route with Studio's skeletons; not a Sim in the neighbourhood
  const isKid = a => !!(a?.rec || a)?.kid;
  const kidGuid = k => "c" + (k.seed >>> 0).toString(16) + (k.k[0] === "t" ? "e" : "d") + k.k.slice(1);
  const jointsOf = a => isPet(a) ? PET_JOINTS.filter(([b]) => a.sk?.at[b] !== undefined) : JOINTS;
  // the face's blend shapes as sliders (the same shapes the game's expressions set; -1 to 1 each way)
  const FACE_SLIDERS = [["brow", "Brows", ["l_brow", "r_brow"]], ["eye", "Eyelids", ["l_eye", "r_eye"]], ["corner", "Mouth corners", ["l_ycorner", "r_ycorner"]],
    ["jaw", "Jaw", ["zb_mouth"]], ["lips", "Lips", ["zt_mouth"]], ["cheek", "Cheeks", ["l_cheekpuff", "r_cheekpuff"]], ["nose", "Nose", ["l_scrunch", "r_scrunch"]]];
  // lighting: the game's portrait lights, and three of ours (directions as the game's: they stay with the camera)
  // (0.72, H1) Create-a-Sim's podium lights (CASPodiumArea, with CAS_lighting.txt's values; the anthropometry
  // session's cas_camera_lighting.json), towards each light in the Sim's own frame (facing +y, its right +x), each
  // colour times its strength: the key from the left-front 38 degrees up, the fill from the right-front, the bounce
  // from below the front, the mirror's bounce from behind on the right, and the CAS skylight (0.3) from above. The
  // overhead halogens are off for the Sim (only their glow counts), and "objects only" lights furniture.
  const CAS_LIGHTS = [[[-0.6998, 0.3714, 0.6101], [1.5, 1.3875, 1.305]], [[0.3173, 0.7302, 0.6051], [0.825, 0.7631, 0.7178]],
    [[-0.1733, 0.7895, -0.5888], [0.7, 0.651, 0.525]], [[0.5972, -0.7913, -0.1311], [0.8, 0.8, 0.8]], [[0, 0, 1], [0.261, 0.2775, 0.3]]];
  // Create-a-Sim's face cameras (the podium's camera_face_* bones), by the age shown (elders use the adult's, as in
  // the game; no camera for babies). (B, 10 Dec) From the research's R10 (`babies_pets_faces.json`, CASCamera.txt):
  // [opening distance, nearest, farthest] in metres from the Sim's upright line (the game opens at the bone, zoom 0,
  // and the wheel goes between its maxzoom and minzoom), the height above the head joint as the Sim stands (the
  // camera's height less the head joint's in Studio's standing pose: adult 1.674, teen 1.580, child 1.133), the
  // camera's angle to the Sim's left (degrees), and how far it drops for each metre it comes in (its zoom
  // direction's slope). The lens is 54 degrees wide whatever the window's shape (`CAS_WIDE`).
  // The teen's height was 0.067 until B: 5.7 cm above the game's camera. The toddler's camera bone sits at 0.35 m,
  // below a toddler's head joint (0.585 m) and tilted only 2 degrees up, so it can't be the same frame as the others;
  // the toddler camera is aimed like the child's (a little above the head joint, level) until a Legacy screenshot
  // shows where Create-a-Sim's toddler face camera really is.
  const CAS_CAMERA = {
    Adult: {d: [0.669, 0.525, 0.795], above: 0.026, side: 6.8, drop: 0.249},     // (camera 1.70 m up)
    Teen: {d: [0.676, 0.531, 0.794], above: 0.010, side: 5.8, drop: 0.213},      // (1.59 m)
    Child: {d: [0.555, 0.506, 0.753], above: 0.037, side: 6.8, drop: 0.177},     // (1.17 m)
    Toddler: {d: [0.462, 0.392, 0.592], above: 0.02, side: 6.5, drop: -0.035}};   // (see above)
  const CAS_WIDE = 54;
  const LIGHTS = [["", "As the game lights portraits"],
    ["daylight", "Daylight", [[[0.3, 0.6, 0.75], [1.5, 1.45, 1.35]], [[0, 0, 1], [0.6, 0.7, 0.85]], [[0, 0.8, -0.6], [0.35, 0.33, 0.3]], [[-0.4, -0.9, 0.2], [0.4, 0.45, 0.55]]]],
    ["sunset", "Sunset", [[[0.9, 0.35, 0.15], [1.8, 1.0, 0.5]], [[-0.6, 0.5, 0.4], [0.45, 0.4, 0.6]], [[-0.3, -0.9, 0.3], [0.6, 0.4, 0.3]], [[0, 0, 1], [0.25, 0.22, 0.3]]]],
    ["night", "Night, with a lamp", [[[0, 0, 1], [0.35, 0.4, 0.6]], [[0, 0.9, 0.4], [0.25, 0.28, 0.4]], [[0.85, 0.3, 0.4], [1.4, 1.0, 0.6]]]],
    ["cas", "As Create-a-Sim lights a Sim", CAS_LIGHTS],
    ["game", "As in the game"]];
  // (phase 3.3, research E3) The game lights a lot with a few named states, not a colour for every hour
  // (Lighting.txt, the Legacy copy): day, Spring, Autumn, Winter, Overcast and night (vacationNight on a holiday lot,
  // which the Live link can't tell yet), picked by the hour (7:00 to 18:59 is day, the game's "Time - Daytime?"), the
  // season and cloud (Overcast), and faded over 100 seconds. Each light: towards it in the lot's own frame (z up),
  // its colour and strength (sun, sky, fill1, simFill1, simFill2), then the skylight from above. The game's night
  // state is the Base copy's (the EP9 copy only sets its environment colour). GAME_LIGHT_SCALE brings the game's
  // sums to Studio's shading, and GAME_FIT (red, green, blue) matches each state to the game itself: measured on
  // 13 Dec 2026 on the Contender lot in summer, the lawn in Legacy screenshots at 8:00, 12:00, 17:00 (all the same
  // day light) and 22:00 against Scene's lawn on the same lot. The seasons and Overcast weren't measured: they take
  // day's.
  const GAME_LIGHT_SCALE = 0.5, GAME_FADE = 100;
  const GAME_FIT = {day: [0.75, 0.83, 0.82], night: [0.52, 0.57, 0.91]};
  const GL_ = (sun, sky, fill1, sf1, sf2, skyl) => ({lights: [sun, sky, fill1, sf1, sf2].filter(Boolean), sky: skyl});
  const GAME_STATES = {
    day: GL_([[1.5, 1.2, 2], [0.97, 0.94, 0.83], 2], [[-1.5, -1.2, 2], [0.8, 0.8, 0.73], 0.5], [[1, 1, -1], [1, 0.8, 0.9], 0.5], [[1, -1.2, 1], [1, 0.95, 0.89], 0.5], [[-2, 2, 1], [1, 0.95, 0.89], 1.75], [[1, 1, 1], 0.5]),
    Spring: GL_([[1.5, 1.2, 1.85], [1, 0.98, 0.75], 1.7], [[-1.5, -1.2, 2], [1, 0.99, 0.75], 0.52], [[1, 1, -1], [1, 0.95, 0.7], 0.54], [[1, -1.2, 0.9], [1, 0.87, 0.78], 0.55], [[-2, 2, 0.9], [1, 0.88, 0.79], 1.8], [[1, 1, 1], 0.5]),
    Autumn: GL_([[1.5, 1.2, 1.75], [1, 0.84, 0.7], 1.8], [[-1.5, -1.2, 2], [1, 0.85, 0.75], 0.4], [[1, 1, -1], [1, 0.88, 0.6], 0.5], [[1, -1.2, 0.9], [1, 0.96, 0.88], 0.65], [[-2, 2, 0.9], [1, 0.93, 0.8], 1.8], [[1, 1, 1], 0.5]),
    Winter: GL_([[1.5, 1.2, 1.65], [0.89, 0.88, 0.92], 1.73], [[-1.5, -1.2, 2], [0.87, 0.95, 0.93], 0.4], [[1, 1, -1], [1, 1, 1], 0.5], [[1, -1.2, 0.9], [0.91, 0.92, 1], 0.5], [[-2, 2, 0.9], [0.91, 0.95, 1], 1.75], [[1, 1, 1], 0.5]),
    Overcast: GL_([[1.5, 1.2, 2], [0.9, 0.98, 1], 1.1], [[-1.5, -1.2, 2], [0.9, 1, 0.98], 0.5], [[1, 1, -1], [0.9, 0.98, 1], 0.5], [[1, -1.2, 1], [1, 0.95, 0.89], 0.6], [[-2, 2, 1], [1, 0.95, 0.89], 1.85], [[1, 1, 1], 0.5]),
    night: GL_([[-1.5, -1, 2], [0.45, 0.45, 1], 0.6], [[1.5, 1, 1], [0.25, 0.25, 1], 0.6], null, [[-1.25, -0.75, 1.2], [0.82, 0.8, 0.8], 1], [[1.25, 0.75, 1.2], [0.82, 0.8, 0.8], 0.6], [[0.25, 0.25, 0.3], 0.75])};
  // the sky behind a lot for each state (the game's sky boxes: lotskyboxday, ...autumn, ...overcast, ...night; there's
  // none for spring or winter, which use the day one): ours, as plain gradients, and the ground under it in snow when
  // snow lies
  const GAME_SKY = {day: ["#5d9bd5", "#cfe6f6", "#9cbf72", "#6f9650"], Spring: ["#5d9bd5", "#cfe6f6", "#9cbf72", "#6f9650"],
    Autumn: ["#6f9cc4", "#e3dcc8", "#b0905a", "#7d6038"], Winter: ["#5d9bd5", "#cfe6f6", "#a9b39c", "#7d8a72"],
    Overcast: ["#8a939b", "#c8cdd1", "#86936f", "#5f6b52"], night: ["#070b1d", "#1d2b4f", "#22272e", "#121519"]};
  const SNOW_GROUND = {day: ["#e9eef4", "#c9d1db"], night: ["#59627a", "#3a4156"]};
  const TOOLS = [["move", "Select", "Click to select; drag to move it round the floor (V)"],
                 ["pose", "Pose", "Drag the round handles to pose the selected Sim (P)"],
                 ["look", "Look", "Drag to look round the scene (L)"]];
  const VIEWS = [["front", "Front", "Look at the selected Sim from the front"], ["side", "Side", "Look at the selected Sim from the side"],
                 ["top", "Top", "Look down from above"], ["close", "Close-up", "Close up on the selected Sim's face"],
                 ["cas", "Create-a-Sim", "The face as Create-a-Sim's camera shows it"],
                 ["portrait", "Game portrait", "Framed as the game's saved portraits are"],
                 ["fit", "Fit", "Fit everyone in (F)"]];
  const ZOOM = [0.3, 12], ZOOM_LOT = 0.045, GAP = 0.7, UNDO_MAX = 200, AUTOSAVE_MS = 5000;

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
    return {...r, keys: r.keys || [], sound: r.sound || null, motion: r.motion || null, wear: r.wear || null, place: {...r.place}, seat: r.seat && {...r.seat}, ...(r.oneSpot ? {oneSpot: {...r.oneSpot}} : {}), pose: a?.sk ? {q: a.sk.q.map(x => x.slice()), t: a.sk.t.map(x => x.slice())} : r.pose};
  };
  const put = (part, v) => {
    if (part === "items") {
      const sameList = v.length === S.scene.items.length && v.every((it, k) => it.key === S.scene.items[k].key);
      if (sameList) v.forEach((it, k) => {
        const {place, ...rest} = it, cur = S.scene.items[k];
        for (const key of Object.keys(cur)) if (key !== "place" && !(key in rest)) delete cur[key];   // (a style chosen after the copy: undone too)
        Object.assign(cur, rest); Object.assign(cur.place, place);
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
    Object.assign(r, rest); Object.assign(r.place, place); r.seat = seat && {...seat};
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
    const before = parts.map(take), doc = S.docN;
    let r = fn();
    if (r?.then) { S.held = true; try { r = await r; } finally { S.held = false; } }
    if (!S.open || !S.scene || S.docN !== doc) return false;   // (0.74: another scene was opened meanwhile: not its step)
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
    dragStep = null; sideAndTop(); tableCheck();
  };
  const step = async back => {
    if (held()) return;
    gz = null;   // (a ring drag under way ends with it)
    settle();
    const from = back ? S.done : S.undone, to = back ? S.undone : S.done, s = from.pop();
    if (!s) return;
    stopPlay();
    s.parts.forEach((p, k) => put(p, back ? s.before[k] : s.after[k]));
    to.push(s); S.dirty = true;
    await refresh();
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
  const faceQuery = r => new URLSearchParams({outfit: r.outfit || "everyday", oseed: r.oseed || 0, pose: ""});   // (the outfit and seed, as Faces asks for them)
  async function ready3d() {   // the very first time, the game's 3D files are read once (a few minutes)
    const first = await api("/api/face3d/status?retry=1");
    if (first.error) throw new Error(first.error);
    for (let t0 = Date.now(), s = first; s.state !== "ready";) {
      if (!S.open) throw new Error("");
      if (Date.now() - t0 > 10 * 60e3) throw new Error("reading the game's 3D files is taking too long");
      busy(`Reading the game's 3D files (the first time takes a few minutes)`, s.progress?.pct || 1);
      await new Promise(r => setTimeout(r, 700));
      s = await api("/api/face3d/status");
      if (s.error) throw new Error(s.error);
    }
  }
  // who Scene can draw: as 3D faces can, and Sims who have died too (as ghosts, or as they were in life)
  const sceneAble = x => !!x && !x.gone && (x.species ? !x.dead : F3D_AGES.includes(x.age));
  const useCache = new Map();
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
        .then(r => { if (r?.uses) { usesBy.set(k, r.uses); if (S.open) right(); } else usesBy.delete(k); }).catch(() => usesBy.delete(k));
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
    catch (e) { a.busy = false; a.err = `Couldn't open their parents' neighbourhood: ${(e.message || "it didn't answer").replace(/\.$/, "")}. Try again.`; return; }
    const parentOf = (g, h) => g[0] === "p" ? (x => x && {first: x.name})((PH.sims || []).find(x => x.id === g.slice(1))) : whoOf(g, h);
    const A = parentOf(k.a, ha), B = parentOf(k.b, hb);
    try {
      if (!A || !B) { a.err = `${r.name || "Their child"} is left out of the picture: ${k.a[0] === "p" || k.b[0] === "p" ? "a parent isn't in My photo Sims or their neighbourhood" : `their parents aren't in ${across ? "their neighbourhoods" : "this neighbourhood"}`} any more.`; a.busy = false; return; }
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
        const uk = `kid|${st.age}|${sex}|${r.stance}`;
        let u = useCache.get(uk);
        try { u ||= await api(`/api/studio/use/${encodeURIComponent(S.scene.hood)}/${r.guid}.json?use=${encodeURIComponent(r.stance)}&${kidUseQuery(a)}`); } catch (e2) { u = {error: e2.message}; }
        if (u?.studio) { useCache.set(uk, u); start = u.studio; a.useProp = u.prop || null; }
        else { S.err = `Couldn't use that pose for ${r.name || "their child"}: ${(u?.error || "it couldn't be read").replace(/\.$/, "")}. Try again with another pose.`; r.stance = ""; r.seat = null; a.pending = null; }
      }
      a.stage = st; a.start = start; a.sk = M.skeleton(a.start); a.start0 = M.skeleton(a.start); a.loaded = loadKey(r);
      applyPending(a);
    } catch (e) { a.err = `Couldn't put ${r.name || "their child"} in the scene: ${(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; }
    a.busy = false;
  }
  async function loadActor(a) {
    const r = a.rec;
    a.busy = true; a.err = "";
    if (r.kid) return loadKid(a);
    if (r.photo) return loadPhoto(a);
    const hood = hoodOf(r);
    if (!a.sim) {
      try { await hoodData(hood); } catch (e) { a.busy = false; a.err = `Couldn't open ${hoodLabel(hood)}: ${(e.message || "it didn't answer").replace(/\.$/, "")}. Try again.`; return; }
      a.sim = whoOf(r.guid, hood);
    }
    if (!a.sim || !sceneAble(a.sim)) {
      a.busy = false; a.stage = null; a.sk = null;
      a.err = `${r.name || "This Sim"} isn't in ${hood === S.scene.hood ? "this neighbourhood" : hoodLabel(hood)} any more, so they're left out of the picture.`;
      return;
    }
    r.name = fullName(a.sim);
    try {
      const mateRec = r.with && S.scene.sims.find(x => x.guid === r.with && hoodOf(x) === hood);   // (a couple pose: both from one neighbourhood)
      const mate = /^c-/.test(r.stance || "") && mateRec ? r.with : "";
      const q = faceQuery(r);
      q.set("body", "whole"); q.set("studio", "1");
      const useKey = /^u-/.test(r.stance || "") ? r.stance : "";   // (step 4b) one of Studio's own poses: its skeleton comes from Studio's route
      if (r.stance && !useKey) q.set("stance", r.stance);
      if (mate) q.set("with", mate);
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
        const uk = `${hood}|${a.sim.guid}|${r.age || ""}|${useKey}|${readOf(hood, a.sim)}`;
        let u = useCache.get(uk);
        try { u ||= await api(`/api/studio/use/${encodeURIComponent(hood)}/${a.sim.guid}.json?use=${encodeURIComponent(useKey)}${r.age ? "&age=" + encodeURIComponent(r.age) : ""}`); } catch (e) { u = {error: e.message}; }
        if (u?.studio) { useCache.set(uk, u); start = u.studio; a.useProp = u.prop || null; }
        else {   // (a pose this game or age hasn't got: they stand instead, and are still drawn)
          S.err = `Couldn't use that pose for ${a.sim.first || r.name || "this Sim"}: ${(u?.error || "it couldn't be read").replace(/\.$/, "")}. Try again with another pose.`;
          r.stance = ""; r.seat = null; a.pending = null;
        }
      }
      a.stage = got.face; a.start = start; a.sk = M.skeleton(a.start); a.start0 = M.skeleton(a.start); a.loaded = loadKey(r);
      a.read = readOf(hood, a.sim);   // (Part 9: see freshen)
      if (isPet(a)) loadPetFaces();
      applyPending(a);
    } catch (e) { a.err = `Couldn't put ${a.sim.first || r.name || "this Sim"} in the scene: ${(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; }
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
    if (!p || !a.sk || p.q.length !== a.sk.q.length || stoodUp(a, p)) { if (a.sk && a.rec.hands) handShape(a, a.rec.hands); return; }
    a.sk.q = p.q.map(x => x.slice()); a.sk.t = p.t.map(x => x.slice());
  }
  function syncItems() {   // the furniture's drawings follow the scene's list (each kind and style fetched once)
    const ck = (key, model) => key + "|" + (model || ""), have = new Map(S.items.map(it => [ck(it.key, it.stage?.model), it]));
    S.items = S.scene.items.map(r => {
      const got = have.get(ck(r.key, r.model));
      return {key: r.key, rec: r, stage: got?.stage || null, use: got?.use || "", slots: got?.slots || [], label: got?.label || r.label, err: "", slot: undefined};
    });
  }
  const objCache = new Map();
  const OBJ_KEPT = 160;   // (Part 9: the most kept; the oldest go first)
  const keepObj = (ck, r) => { objCache.delete(ck); objCache.set(ck, r); while (objCache.size > OBJ_KEPT) objCache.delete(objCache.keys().next().value); };
  async function loadItem(it) {
    try {
      // (Part 9) a thing taken off a lot is kept by its neighbourhood and that neighbourhood's reading too: lot and
      // record numbers repeat across neighbourhoods, and a lot saved again in the game numbers its records afresh
      const model = it.rec.model || "", lm = LOT_MODEL.exec(model);
      const ck = it.key + "|" + model + (lm ? `|${S.scene.hood}|${hoodNow(S.scene.hood)?.stamp || 0}` : "");
      let r = objCache.get(ck);
      if (r) keepObj(ck, r);
      if (!r) {
        // (step 4b) another of the game's styles of this piece, through Studio's own route
        // (13e: lm, a thing taken off the scene's lot, with its own recolour)
        r = await api(lm ? `/api/studio/lotthing.json?hood=${encodeURIComponent(S.scene.hood)}&id=${lm[1]}&n=${lm[2]}&dz=${(lm[3] === "m" ? -1 : 1) * lm[4] / 1000}`
          : /^cc[0-9a-f]{16}$/.test(model) ? `/api/studio/ccobject.json?id=${model}`   // (0.44: a piece from Downloads)
          : model ? `/api/studio/object/${encodeURIComponent(it.key)}.json?model=${encodeURIComponent(model)}` : `/api/face3d/object/${encodeURIComponent(it.key)}.json`);
        if (r?.error || !r?.body) throw new Error(r?.error || "the tracker didn't answer");
        if (lm) r.model = model;
        keepObj(ck, r);
      }
      Object.assign(it, {stage: r, use: r.use, slots: r.slots || [], label: r.label});
      it.rec.label = r.label;
    } catch (e) { it.err = `Couldn't add the ${(it.label || "piece").toLowerCase()}: ${(e.message || "").replace(/\.$/, "")}. Try again.`; }
  }
  // (13e) a thing from the scene's lot: lot_<lot>_<record>_<p or m><its height above the floor, mm>
  const LOT_MODEL = /^lot_(\d{1,5})_(\d{1,5})_([pm])(\d{1,6})$/;
  const pieceBox = r => {   // a piece's footprint, so it's placed by its middle
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    const bytes = b64 => new Float32Array(Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
    for (const pt of [...r.body.parts, ...(r.hair?.more || [])]) {
      const p = bytes(pt.mesh.pos);
      for (let k = 0; k < p.length; k += 3) { x0 = Math.min(x0, p[k]); x1 = Math.max(x1, p[k]); y0 = Math.min(y0, p[k + 1]); y1 = Math.max(y1, p[k + 1]); }
    }
    return {x0, x1, y0, y1};
  };

  // ---- (0.46) things a Sim holds: the game's own hand props (studio_server.HELD), each drawn as a piece of its own
  // whose points are all tied to the hand bone, so the view moves it with the hand as it skins the Sim (every pose,
  // move and dance). rec.hold is "<item>|<l or r>"; a.held is what's drawn for it ({key, stage, rec}).
  const heldOf = r => { const m = /^([a-z]+)\|([lr])$/.exec(r?.hold || ""); return m ? {item: m[1], hand: m[2]} : null; };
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
  const tableNear = a => !!tableAt(a);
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
  const heldWant = a => { if (useHeld(a)) return `use:${propOf(a).key}|${usePieces(a).map(p => p.bone).join(",")}`; const h = heldOf(a.rec); return h && a.sk && !isPet(a) && a.sk.at[h.hand + "_hand"] !== undefined ? `${h.item}|${h.hand}` : ""; };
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
    const [item, hand] = want.split("|"), n = a.sk.num[a.sk.at[hand + "_hand"]];
    const key = `${want}|${n}`;
    if (a.held?.key === key) return;
    S.heldStages ||= new Map();
    if (S.heldStages.has(item) && !S.heldStages.get(item)) { a.held = null; return; }   // (couldn't be had: said once)
    let r = S.heldStages.get(item);
    if (!r) {
      try { r = await api(`/api/studio/held.json?item=${encodeURIComponent(item)}`); } catch (e) { r = {error: e.message}; }
      if (r?.error || !r?.body) {
        S.heldStages.set(item, null); a.held = null;
        const what = S.heldList?.find(h => h[0] === item)?.[1] || "it", name = what === "it" ? "it" : "the " + (/^[A-Z]{2}/.test(what) ? what : what[0].toLowerCase() + what.slice(1));
        const why = (r?.error || "the tracker didn't answer").replace(/\.$/, "").replace(/^The /, "the ");
        S.err = `Couldn't give ${who(S.actors.indexOf(a))} ${name}: ${why}. Try again.`;
        return;
      }
      S.heldStages.set(item, r);
    }
    if (!(n >= 0 && n < 96)) { a.held = null; return; }
    a.held = {key, owner: a, label: r.label, stage: heldRig(r, n, r.grip, hand), rec: {get place() { return a.rec.place; }, get hidden() { return a.rec.hidden; }}};
  }
  const syncHeld = async () => { for (const a of S.actors) if (a.sk) await loadHeld(a); };
  // a view that moves each Sim's prop with them: poseActor for a Sim poses its prop too (slotOf: the prop's slot)
  const heldFollow = (view, slotOf) => {
    const raw = view.poseActor;
    view.poseActor = (k, bones) => { raw(k, bones); const j = slotOf(k); if (j !== undefined && j >= 0) raw(j, bones); };
  };

  // everything the scene needs, fetched; then the picture is made again if what's in it changed
  async function refresh() {
    const need = S.actors.filter(a => !a.busy && (!a.stage || a.loaded !== loadKey(a.rec)) && !a.err);
    const needItems = S.items.filter(it => !it.stage && !it.err);
    const needRoom = !!roomId() && S.room?.id !== roomId();
    if (!roomId()) S.room = null;
    else if (S.room && S.scene.lot && S.room.id === roomId()) S.room.rec.place.turn = S.scene.lot.turn || 0;   // (only turned: nothing fetched)
    if (need.length || needItems.length || needRoom) {
      try { await ready3d(); } catch (e) { if (S.open && e.message) S.err = `Couldn't read the game's 3D files: ${e.message}. Try again.`; busy(""); draw(); return; }
      if (needRoom) await loadRoom();
      let k = 0;
      const total = need.length + needItems.length;
      for (const a of need) {
        busy(total > 1 ? `Getting them ready (${++k} of ${total})` : `Getting ${who(S.actors.indexOf(a))} ready`, 100 * k / (total + 1));
        await loadActor(a);
        if (!S.open) return;
      }
      for (const it of needItems) { busy(`Fetching the ${(it.label || "piece").toLowerCase()}`, 100 * (++k) / (total + 1)); await loadItem(it); }
      busy("");
    }
    S.actors.forEach(a => { if (a.pending && a.sk) applyPending(a); });
    S.actors.forEach((a, i) => { if (a.rec.seat) seatPlace(i); });
    if (!S.open) return;
    await syncHeld();
    if (!S.open) return;
    refVideoLoad();
    loadExtras();
    render();
  }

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
    if (!Q.told) { Q.told = true; toast("Drawing more simply to keep up. Quality is in the View menu."); }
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
    old.replaceWith(cv);
    cv.style.width = sz.w + "px"; cv.style.height = sz.h + "px";
    S.viewKey = key;
    S.actors.forEach(a => { a.slot = undefined; }); S.items.forEach(it => { it.slot = undefined; });
    wireCanvas(cv);
    cv.style.background = f3dBackdropCss(backdropStops());
    if (!have.length && !its.length) { fxLive(); return true; }
    if (!S3View.able()) { S.err = "Scene needs WebGL 2, which this window doesn't have, so it can't draw. Faces and Babies still work."; return true; }
    const places = [...have.map(a => a.rec.place), ...its.map(it => it.rec.place)];
    S.view = S3View(cv, [...have.map(a => a.stage), ...its.map(it => it.stage)], {backdrop: backdropOf, size: sz.px, places, shadows: () => !S.scene.noshadows && quality() !== "light", ghost: ghostAt, lot: lotView, wide: () => !!lotInfo()});
    if (S.view) lensDraw(S.view, fxLive);   // (step 8: effects and captions follow every picture; 0.72: Create-a-Sim's closer camera while its view is on)
    if (S.view) heldFollow(S.view, k => { const a = S.actors.find(x => x.slot === k); return a?.held && heldWant(a) ? a.held.slot : undefined; });
    S.viewSize = sz.w + "x" + sz.h + "@" + sz.px[0]; S.viewSlots = uids([...have, ...its]);
    if (!S.view) { S.err = "Scene needs WebGL 2, which this window doesn't have, so it can't draw. Faces and Babies still work."; return true; }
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
  // the expression with the face sliders added on top
  const faceWeights = a => {
    const base = isPet(a) ? petFaces(a).find(x => x[0] === a.rec.expr)?.[2] || null : (S.expressions || {})[a.rec.expr] || null, extra = a.rec.face || {};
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
  // the light state the game is using (E3's chooser), from a Live link reading; null without one
  const gameStateOf = lv => {
    const h = lv?.clock?.hour;
    if (typeof h !== "number") return null;
    if (h < 7 || h > 18) return "night";
    const w = lv.weather || {};
    return w.cloudy ? "Overcast" : ({Spring: "Spring", Autumn: "Autumn", Winter: "Winter"}[w.season] || "day");
  };
  const followLive = () => { const lv = liveReading(); return lv && lv.hood === S.scene.hood ? lv : null; };
  const gameFade = () => {   // [from, to, share of the way] (a change seen while open fades over 100 s; the first is at once)
    const lv = (S.scene.light === "game" || S.scene.weather === "game") ? followLive() : null, st = gameStateOf(lv), now = performance.now() / 1000;
    if (st) GS.seen = st;
    const want = st || GS.seen || "day";
    if (!GS.at) { GS.from = GS.to = want; GS.at = now; }
    else if (want !== GS.to) { GS.from = Math.min(1, (now - GS.at) / GAME_FADE) >= 0.5 ? GS.to : GS.from; GS.to = want; GS.at = now; }
    return [GS.from, GS.to, Math.min(1, (now - GS.at) / GAME_FADE)];
  };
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
    const [a, b, w] = gameFade(), ground = weatherNow().ground;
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
  const lightUp = v => { v.setLights?.(lights(), S.scene.light === "game"); v.setWeather?.(weatherNow()); };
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
      WX.raf = requestAnimationFrame(tick);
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
    lotLifeStart();   // (1.05: a lot's fans and doors)
    weatherLoop();   // (phase 3.3: rain, snow and the game's light kept moving)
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
    for (const a of shown()) for (const b of ["head", "l_foot", "r_foot", "l_hand", "r_hand"]) { const w = worldOf(a, b); if (w) pts.push(w); }
    for (const it of shownItems()) if (it.slot !== undefined) pts.push(S.view.placed([0, 0, 0.4], it.slot));
    if (!pts.length || !S.view) return resetView();
    const lo = [0, 1, 2].map(k => Math.min(...pts.map(p => p[k]))), hi = [0, 1, 2].map(k => Math.max(...pts.map(p => p[k])));
    const span = Math.max(hi[0] - lo[0], hi[1] - lo[1], (hi[2] - lo[2]) * 1.1, 0.5);
    // (a little room round them; 0.95: by the frame's own height where that's under a grown Sim's, as for a scene of
    // a baby lying down, which was framed 20 cm tall and then zoomed three times closer)
    const f = S.view.frame, asp = S.view.camera?.asp, high = f?.s && asp ? 1.4 * (f.dist || 3.3868) / (f.s * asp) : 1.8;
    cam().zoom = Math.max(ZOOM[0], Math.min(ZOOM[1], 1.55 / span * Math.min(1, high / 1.8)));
    draw();
    lookAt([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]);
  }
  function viewOf(key) {
    cam().cas = null;
    if (key === "fit") return fit();
    const i = selSims()[0] ?? 0, a = act(i), t = simRec(i)?.place.turn || 0, hip = a && worldOf(a, "pelvis");
    if (key === "front") { viewTo(-t, 0); cam().zoom = 1; }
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
  }

  // ---------------------------------------------------------------- posing
  function handShape(a, key, sides = ["l", "r"]) {
    if (!a.sk || !a.start) return;
    const start = M.skeleton(a.start);
    for (const s of sides) {
      const sign = s === "r" ? 1 : -1, shape = F3D_HAND_SHAPES[key];
      for (const [f, bones] of Object.entries(FINGERS)) bones.forEach((b, j) => {
        const i = a.sk.at[s + "_" + b];
        if (i === undefined) return;
        if (!shape) { a.sk.q[i] = start.q[i].slice(); return; }
        const v = shape[f][j];
        if (f !== "thumb") a.sk.q[i] = M.axisQ([0, 0, 1], sign * v * deg);
        else if (j === 0) a.sk.q[i] = M.qmul([0.3827, 0, 0, 0.9239], M.axisQ([0, 0, 1], sign * v * deg));
        else a.sk.q[i] = M.axisQ([1, 0, 0], v * deg);
      });
    }
  }
  // (step 3) a joint turned by a drag: sideways about the upright, up and down about the camera's sideways line (an
  // elbow or knee only bends); in the Sim's own space
  function dragJoint(a, n, dx, dy) {
    const sk = a.sk, i = sk.at[n];
    if (i === undefined) return;
    if (M.limitOf(n)?.hinge) { sk.q[i] = M.qmul(sk.q[i], M.axisQ([1, 0, 0], dy * 0.01)); return; }
    const c = S.view.camera, t = a.rec.place.turn || 0, cs = Math.cos(-t), sn = Math.sin(-t);
    const right = [-Math.cos(c.yaw), Math.sin(c.yaw), 0], r2 = [cs * right[0] - sn * right[1], sn * right[0] + cs * right[1], 0];
    M.turnWorld(sk, i, [0, 0, 1], dx * 0.01);
    M.turnWorld(sk, i, M.unit(r2), dy * 0.01);
  }
  // (0.21) one movement of a handle: then the mirrored side, the pins (a pinned hand or foot dragged takes its pin
  // with it), the limits and the picture
  function moveHandle(a, n, dx, dy, deep) {
    dragHandle(a, n, dx, dy, deep); mirrorLive(a, n);
    const P = pinsOf(a);
    if (P?.[n]) P[n] = M.world(a.sk)[a.sk.at[n]].t.slice();
    applyPins(a, n);
    limit(a); posed(a); draw();
  }
  function dragHandle(a, n, dx, dy, deep = false) {
    if (!deep && (S.scene.points || "main") === "joints" && S.tool !== "move" && !HANDLES.swivel.some(([x]) => x === n)) return dragJoint(a, n, dx, dy);
    const sk = a.sk, i = sk.at[n], W = M.world(sk), side = n[0] === "r" ? 1 : -1;
    if (deep && (limbOf(a, n) || n === "pelvis")) {   // (Shift or the wheel: nearer or further away, up the screen is further)
      const ax = camAxes(a, W[i].t);
      if (!ax) return;
      const mv = M.scale(ax.f, -dy * ax.mpp);
      if (limbOf(a, n)) return void M.reach(sk, ...limbOf(a, n), M.add(W[i].t, mv));
      const feet = ["l_foot", "r_foot"].map(f => [f, W[sk.at[f]]?.t]), r = sk.at.root_trans ?? i;
      sk.t[r] = M.add(sk.t[r], mv);
      for (const [f, was] of feet) if (was) M.reach(sk, ...limbOf(a, f), was);
      return;
    }
    if (n === "head") sk.q[i] = M.qmul(M.qmul(sk.q[i], M.axisQ([0, 1, 0], -dx * 0.01)), M.axisQ([1, 0, 0], dy * 0.01));
    else if (limbOf(a, n)) {
      const at = S.view.project(W[i].t, a.slot), mv = S.view.unproject(dx, dy, at.depth, a.slot);
      M.reach(sk, ...limbOf(a, n), M.add(W[i].t, mv));
    } else if (n === "spine2") {
      for (const b of ["spine1", "spine2"]) if (sk.at[b] !== undefined) { M.turnWorld(sk, sk.at[b], [1, 0, 0], -dy * 0.005); M.turnWorld(sk, sk.at[b], [0, 0, 1], dx * 0.005); }
    } else if (n === "pelvis") {
      const feet = ["l_foot", "r_foot"].map(f => [f, W[sk.at[f]]?.t]);
      const at = S.view.project(W[i].t, a.slot), mv = S.view.unproject(dx, dy, at.depth, a.slot), r = sk.at.root_trans ?? i;
      sk.t[r] = M.add(sk.t[r], mv);
      for (const [f, was] of feet) if (was) M.reach(sk, ...limbOf(a, f), was);
    } else if (n.endsWith("_clavicle")) M.turnWorld(sk, i, [0, 1, 0], side * dy * 0.008);
    else if (n.endsWith("_forearm") || n.endsWith("_calf")) {
      const [up, , end] = LIMBS[n[0] + (n.endsWith("_forearm") ? "_hand" : "_foot")], U = sk.at[up], E = sk.at[end], endQ = W[E].q;
      M.turnWorld(sk, U, M.unit(M.sub(W[E].t, W[U].t)), dx * 0.01);
      M.keepTurn(sk, E, endQ);
    } else {
      const f = Object.keys(FINGERS).find(k => n.includes(k)), s = n[0], bones = FINGERS[f].map(b => sk.at[s + "_" + b]);
      if (f === "thumb") {
        for (const b of bones.slice(1)) if (b !== undefined) sk.q[b] = M.qmul(sk.q[b], M.axisQ([1, 0, 0], -dy * 0.012));
        if (bones[0] !== undefined) sk.q[bones[0]] = M.qmul(sk.q[bones[0]], M.axisQ([0, 0, 1], side * dx * 0.01));
      } else {
        bones.forEach((b, j) => { if (b !== undefined) sk.q[b] = M.qmul(sk.q[b], M.axisQ([0, 0, 1], side * dy * 0.012 * (j ? 1.15 : 1))); });
        if (bones[0] !== undefined) sk.q[bones[0]] = M.qmul(sk.q[bones[0]], M.axisQ([1, 0, 0], dx * 0.006));
      }
    }
  }
  // (easier posing) one click for the arms, legs or head: each hand or foot sent to a place on the Sim's own body
  // (they face +y, their left at -x) and the limb bent to reach it, as dragging its handle does; one step of Undo
  const QUICK = {arms: [["down", "Arms down"], ["hips", "Hands on hips"], ["cross", "Arms crossed"], ["front", "Hands together"],
                        ["behind", "Hands behind back"], ["up", "Arms up"], ["wave", "Wave"]],
                 legs: [["together", "Feet together"], ["apart", "Feet apart"], ["step", "Step forward"]],
                 head: [["ahead", "Ahead"], ["left", "Look left"], ["right", "Look right"], ["up", "Look up"], ["down", "Look down"], ["tilt", "Tilt"]]};
  async function quickPose(kind, how) {
    const i = selSims()[0], a = act(i);
    if (!a?.sk || isPet(a) || a.rec.locked || a.busy || S.playing) return;
    if (kind === "legs" && seated(a)) return toast("Their legs are as the seat has them.");
    a.pins = null;   // (a new pose for the limbs: pins let go)
    await change(["s" + i], () => {
      const sk = a.sk, W = M.world(sk), at = n => sk.at[n] !== undefined ? W[sk.at[n]].t : null;
      const P = at("pelvis"), C = at("spine2") || P, H = at("head") || C;
      if (!P) return;
      // (an adult's measurements, scaled to this Sim by their hip height: a child's hands stay on their own hips)
      const k = Math.max(0.35, Math.min(1.2, (P[2] - (at("l_foot")?.[2] ?? 0)) / 1.05));
      const off = (p, x, y, z) => [p[0] + x * k, p[1] + y * k, p[2] + z * k];
      const put = (n, p, pole) => limbOf(a, n) && sk.at[n] !== undefined && M.reach(sk, ...limbOf(a, n), p, pole);
      if (kind === "arms") {
        for (const sd of ["l", "r"]) {
          const s = sd === "l" ? -1 : 1, sh = at(sd + "_upperarm") || C;
          const wave = how === "wave" && sd === "r";
          // where the hand goes, and the way the elbow points (out to the side and back for hands on hips, forward
          // for crossed arms...)
          const [goal, pole] = {down: [off(P, s * 0.24, 0.02, -0.12), off(sh, s * 0.1, -0.3, -0.3)],
                                hips: [off(P, s * 0.18, -0.01, 0.06), off(sh, s * 0.5, -0.25, -0.2)],
                                cross: [off(C, -s * 0.15, 0.16, -0.15), off(sh, s * 0.25, 0.45, -0.25)],
                                front: [off(C, s * 0.03, 0.3, -0.12), off(sh, s * 0.35, 0.1, -0.4)],
                                behind: [off(P, s * 0.08, -0.16, 0.06), off(sh, s * 0.2, -0.4, -0.3)],
                                up: [off(sh, s * 0.14, 0.05, 0.6), off(sh, s * 0.5, 0, 0.2)],
                                wave: wave ? [off(sh, 0.28, 0.06, 0.38), off(sh, 0.5, 0, -0.1)] : [off(P, -0.24, 0.02, -0.12), off(sh, -0.1, -0.3, -0.3)]}[how] || [];
          if (goal) put(sd + "_hand", goal, pole);
        }
      } else if (kind === "legs") {
        for (const sd of ["l", "r"]) {
          const s = sd === "l" ? -1 : 1, f = at(sd + "_foot");
          if (!f) continue;
          const goal = {together: [P[0] + s * 0.07 * k, P[1], f[2]], apart: [P[0] + s * 0.24 * k, P[1], f[2]],
                        step: sd === "l" ? [P[0] - 0.1 * k, P[1] + 0.28 * k, f[2]] : [P[0] + 0.1 * k, P[1] - 0.05 * k, f[2]]}[how];
          if (goal) put(sd + "_foot", goal, at(sd + "_thigh") ? off(at(sd + "_thigh"), 0, 0.5, -0.3) : null);   // (knees forward)
        }
      } else if (kind === "head" && sk.at.head !== undefined) {
        const h = sk.at.head, n = sk.at.neck;
        if (a.start0) { sk.q[h] = a.start0.q[h].slice(); if (n !== undefined) sk.q[n] = a.start0.q[n].slice(); }   // (from the body pose's own)
        a.rec.look = "";   // (a head turned by hand no longer looks at the camera or another Sim)
        const turn = (axis, ang) => { if (n !== undefined) M.turnWorld(sk, n, axis, ang * 0.4); M.turnWorld(sk, h, axis, ang * 0.6); };
        if (how === "left") turn([0, 0, 1], 30 * deg);
        if (how === "right") turn([0, 0, 1], -30 * deg);
        if (how === "up") turn([1, 0, 0], 22 * deg);
        if (how === "down") turn([1, 0, 0], -22 * deg);
        if (how === "tilt") turn([0, 1, 0], 14 * deg);
      }
      limit(a);
    });
    posed(a); draw(); sideAndTop();
  }
  const seated = a => !!a.rec.seat || /^(o-|c-)/.test(a.rec.stance || "");   // (on furniture, or a couple pose such as kneeling)
  const quickHtml = (a, dis) => isPet(a) ? "" : `<details class="sc-more" data-sc-fold="quick"${(store.get("scFolds", {}).quick ?? false) ? " open" : ""}><summary>Quick poses</summary>`
    + Object.entries(QUICK).map(([k, list]) => `<div class="sc-quick" role="group" aria-label="${k === "arms" ? "Arms" : k === "legs" ? "Legs" : "Head"}"><b>${k === "arms" ? "Arms" : k === "legs" ? "Legs" : "Head"}</b>`
      + list.map(([h, t]) => `<button type="button" class="chip-btn" data-sc-quick="${k}|${h}"${dis || (k === "legs" && seated(a)) ? " disabled" : ""}>${t}</button>`).join("") + `</div>`).join("")
    + `<p class="hint">Each click is one step of Undo.</p></details>`;
  // Mirror as you pose: the other side's same limb follows the one being dragged (an arm or a leg, not both)
  const ARM = ["clavicle", "upperarm", "forearm", "wrist", "hand", "thumb0", "thumb1", "thumb2", "index0", "index1", "mid0", "mid1", "pinky0", "pinky1"];
  const LEG = ["thigh", "calf", "foot", "toe"];
  function mirrorLive(a, n) {
    if (!store.get("scMirrorLive", false) || !/^[lr]_/.test(n) || isPet(a) || !a.start0) return;
    const leg = /_(foot|calf|thigh|toe)$/.test(n), other = n[0] === "l" ? "r" : "l", copy = M.copySk(a.sk);
    M.mirror(copy, a.start0, n[0]);
    for (const b of leg ? LEG : ARM) { const i = a.sk.at[other + "_" + b]; if (i !== undefined) a.sk.q[i] = copy.q[i]; }
  }
  let keyStepT = 0;
  function place() { placeHandles(); gizmo(); lotMark(); }
  // the round handles on the selected Sim
  function placeHandles() {
    const box = $("#scHandles");
    if (!box) return;
    const i = selSims()[0], a = i === undefined ? null : act(i);
    // (handles with Select and move too: one Sim selected can be posed without changing tool)
    // (none on a Sim showing copied movement: the picture is the movement's, not the pose the handles would change)
    if (S.tool === "look" || !S.view || !a?.sk || a.slot === undefined || a.rec.locked || S.playing || selSims().length !== 1 || a.shown) { box.innerHTML = ""; box.dataset.key = ""; return; }
    // (with Select and move only the head, hands and feet: the body's handles would cover where a Sim is grabbed)
    const W = M.world(a.sk), pts = S.tool === "move" ? "main" : S.scene.points || "main";
    const list = pts === "joints" ? jointsOf(a).map(([b, t]) => [b, `${t}: drag to turn it, or click it to choose it`])
      : isPet(a) ? PET_HANDLES.filter(([b]) => a.sk.at[b] !== undefined)
      : (pts === "fingers" ? HANDLES.main.filter(([h]) => h.endsWith("_hand")) : HANDLES.main).concat(pts === "main" ? (S.tool === "pose" ? HANDLES.swivel : []) : HANDLES[pts]);
    const pins = pinsOf(a) || {};
    const key = i + ":" + pts + ":" + S.viewKey + ":" + S.tool + ":" + Object.keys(pins).join();
    if (box.dataset.key === key && box.children.length) {
      for (const h of box.children) {
        const p = S.view.project(W[a.sk.at[h.dataset.handle]].t, a.slot); if (p) { h.style.left = p.x + "px"; h.style.top = p.y + "px"; }
        h.classList.toggle("on", pts === "joints" && S.joint === h.dataset.handle);
      }
      return;
    }
    box.dataset.key = key;
    const had = box.contains(document.activeElement) ? document.activeElement.dataset.handle : "";   // (a handle with the focus keeps it, say after P)
    box.innerHTML = list.map(([h, tip]) => {
      const b = a.sk.at[h]; if (b === undefined) return "";
      const p = S.view.project(W[b].t, a.slot); if (!p) return "";
      const kind = pts === "joints" ? " body" + (S.joint === h ? " on" : "") : HANDLES.fingers.some(([x]) => x === h) ? " finger" : HANDLES.body.some(([x]) => x === h) ? " body" : HANDLES.swivel.some(([x]) => x === h) ? " body swivel" : "";
      const pin = pins[h] ? " pinned" : "", t = pins[h] ? tip.replace(/:.*/, "") + ": pinned (P to free it)" : LIMBS[h] ? tip + "; P pins it" : tip;
      return `<button type="button" class="f3d-handle${kind}${pin}" data-handle="${h}" title="${esc(t)}" aria-label="${esc(t)}" style="left:${p.x}px;top:${p.y}px"></button>`;
    }).join("");
    box.querySelectorAll("[data-handle]").forEach(h => {
      h.onpointerdown = e => {
        if (e.button === 2) return;   // (a right-click pins a hand or foot instead)
        e.preventDefault(); e.stopPropagation(); try { h.setPointerCapture(e.pointerId); } catch {}
        const k = selSims()[0], x = act(k), was = S.joint;
        if (pts === "joints") { S.joint = h.dataset.handle; S.rtab = "pose"; }
        if (!dragStart(["s" + k])) return;
        let last = [e.clientX, e.clientY], went = 0;
        // (a long press without moving pins a hand or foot, as P does)
        if (e.pointerType !== "mouse") h.dataset.touched = String(Date.now());
        const press = LIMBS[h.dataset.handle] && e.pointerType !== "mouse" ? setTimeout(() => { if (went < 6) { h.onpointermove = null; dragEnd(); togglePin(x, h.dataset.handle); } }, 650) : 0;
        h.onpointermove = ev => {
          const dx = ev.clientX - last[0], dy = ev.clientY - last[1]; last = [ev.clientX, ev.clientY]; went += Math.abs(dx) + Math.abs(dy);
          if (went >= 6) clearTimeout(press);
          moveHandle(x, h.dataset.handle, dx, dy, ev.shiftKey);
        };
        h.onpointerup = h.onpointercancel = () => { clearTimeout(press); h.onpointermove = null; dragEnd(); if (pts === "joints" && was !== S.joint) sideAndTop(); };
      };
      // (a touch's long press pins by its own timer: the menu a touch browser opens then is only kept away)
      h.oncontextmenu = ev => { ev.preventDefault(); if (Date.now() - (+h.dataset.touched || 0) < 2000) return; if (LIMBS[h.dataset.handle]) togglePin(act(selSims()[0]), h.dataset.handle); };
      // (the wheel over a hand or foot moves it nearer or further away; one step of Undo for each run)
      h.onwheel = ev => {
        if (!LIMBS[h.dataset.handle] && h.dataset.handle !== "pelvis") return;
        ev.preventDefault(); ev.stopPropagation();
        const k2 = selSims()[0], x2 = act(k2);
        if (dragStep?.kind !== "wheel:" + k2 && !dragStart(["s" + k2], "wheel:" + k2)) return;
        moveHandle(x2, h.dataset.handle, 0, ev.deltaY < 0 ? -8 : 8, true);
        clearTimeout(keyStepT); keyStepT = setTimeout(dragEnd, 500);
      };
      // (G10) posing without a mouse: Tab to a handle, then the arrow keys (Shift for bigger steps); one step of
      // Undo for each run of key presses
      h.onkeydown = e => {
        if ((e.key === "p" || e.key === "P") && LIMBS[h.dataset.handle] && !e.ctrlKey && !e.altKey && !e.metaKey) {
          e.preventDefault(); e.stopPropagation(); return togglePin(act(selSims()[0]), h.dataset.handle);
        }
        const d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
        if (!d || e.ctrlKey || e.altKey || e.metaKey) return;
        e.preventDefault(); e.stopPropagation();
        const k = selSims()[0], x = act(k), n = e.shiftKey ? 24 : 6;
        if (pts === "joints" && S.joint !== h.dataset.handle) { S.joint = h.dataset.handle; S.rtab = "pose"; right(); }
        if (dragStep?.kind !== "key:" + k && !dragStart(["s" + k], "key:" + k)) return;
        moveHandle(x, h.dataset.handle, d[0] * n, d[1] * n, false);
        clearTimeout(keyStepT); keyStepT = setTimeout(dragEnd, 700);
      };
      h.onfocus = () => { const p = $("#scHint"); if (p) p.textContent = `${h.getAttribute("aria-label")}. With the keyboard: the arrow keys, Shift for bigger steps${LIMBS[h.dataset.handle] ? ", P to pin it" : ""}; Tab goes to the next point.`; };
      h.onblur = () => { if (dragStep) { clearTimeout(keyStepT); dragEnd(); } hint(); };
    });
    if (had) box.querySelector(`[data-handle="${had}"]`)?.focus({preventScroll: true});
  }

  // ---------------------------------------------------------------- posing any way round (0.21)
  // Click the body (Pose tool) to choose the joint that turns that part; it gets rings to drag: three in the bone's
  // own lines (twist red, the two bends green and blue) or the screen's (Q), an outer ring that turns it in the
  // screen's plane and a ball in the middle that turns it any way (half a degree a pixel). Shift snaps to 15 degrees,
  // Ctrl turns finely; the arrow keys, [ and ] turn it from the keyboard. Each drag is one step of Undo. Hands and
  // feet can be pinned (P, a right-click or a long press on their handle): they stay where they are while the rest moves.
  const RING_PX = 54, RING_COLOURS = {a: "#d9534f", b1: "#3fa34d", b2: "#3b7dd8"};
  // the three sliders' and rings' names for each joint (bend, side to side, twist about the bone's own length)
  const jointLabels = n => {
    const b = String(n).replace(/^[lr]_/, "");
    if (/^(head|neck\d?)$/.test(b)) return ["Nod", "Tilt", "Turn"];
    if (/^spine/.test(b)) return ["Lean forwards and back", "Lean to the side", "Twist"];
    if (b === "upperarm") return ["Forwards and back", "Lift and lower", "Twist"];
    if (b === "thigh") return ["Forwards and back", "Out and in", "Twist"];
    if (/^(hand|foot|wrist)$/.test(b)) return ["Bend", "Side to side", "Twist"];
    return ["Bend", "Side to side", "Twist"];
  };
  // the camera's own lines in a Sim's space at a point: right and down on the screen, into the picture; metres a pixel
  function camAxes(a, c) {
    const at = projectOf(a, c);
    if (!at) return null;
    const ru = S.view.unproject(1, 0, at.depth, a.slot), du = S.view.unproject(0, 1, at.depth, a.slot), mpp = M.len(ru);
    if (!(mpp > 0)) return null;
    const r = M.unit(ru), d = M.unit(du);
    let f = M.unit(M.cross(r, d));
    const ahead = projectOf(a, M.add(c, M.scale(f, 0.05)));
    if (ahead && ahead.depth < at.depth) f = M.scale(f, -1);
    return {r, d, f, mpp, at};
  }
  // the joint under a point of the picture: the nearest bone (from its joint to the next), so a click on the upper arm
  // chooses the shoulder that turns it
  function jointAt(a, px, py, within = 22) {
    if (!a?.sk || a.slot === undefined) return null;
    const W = M.world(a.sk), seg = (p, q) => {
      const vx = q.x - p.x, vy = q.y - p.y, l2 = vx * vx + vy * vy, t = l2 ? Math.max(0, Math.min(1, ((px - p.x) * vx + (py - p.y) * vy) / l2)) : 0;
      return Math.hypot(p.x + t * vx - px, p.y + t * vy - py);
    };
    let best = null, bd = within;
    for (const [n] of jointsOf(a)) {
      const i = a.sk.at[n];
      if (i === undefined || /_wrist$/.test(n)) continue;   // (the forearm's twist sits halfway along it: the forearm is the elbow's; Page Down reaches it)
      const p = projectOf(a, W[i].t);
      if (!p) continue;
      let d = Math.hypot(p.x - px, p.y - py) * 0.8;   // (the joint itself counts a little more than its bone)
      const c = /_forearm$/.test(n) && a.sk.at[n[0] + "_hand"] !== undefined ? a.sk.at[n[0] + "_hand"] : a.sk.parent.findIndex((pa, k) => pa === i && M.len(a.sk.t[k]) > 1e-4);
      const q = c >= 0 && projectOf(a, W[c].t);
      if (q) d = Math.min(d, seg(p, q));
      if (d < bd) { bd = d; best = n; }
    }
    return best;
  }
  // pins: hands and feet that stay where they are (in the Sim's own space) while the rest is posed; they last while the
  // same pose is being worked on (a new body pose, Undo or the timeline lets them go)
  const pinsOf = a => a?.pins && a.pinSk === a.sk ? a.pins : null;
  // (a pin already where it belongs isn't solved again, so its arm keeps its own roll; nor is one whose limb holds the
  // joint being turned, so that turn isn't undone)
  function applyPins(a, except = "", joint = "") {
    const P = pinsOf(a);
    if (!P) return;
    const W = M.world(a.sk);
    for (const [n, p] of Object.entries(P)) {
      const L = limbOf(a, n);
      if (n === except || !L || a.sk.at[n] === undefined || (joint && L.flat().includes(joint))) continue;
      if (M.len(M.sub(W[a.sk.at[n]].t, p)) < 1e-4) continue;
      M.reach(a.sk, ...L, p);
    }
  }
  function togglePin(a, n) {
    if (!LIMBS[n] || !a?.sk || a.sk.at[n] === undefined) return;
    if (a.pinSk !== a.sk) { a.pins = {}; a.pinSk = a.sk; }
    const name = isPet(a) ? "paw" : n.endsWith("_hand") ? "hand" : "foot";
    if (a.pins[n]) { delete a.pins[n]; toast(`The ${name} is free again`); }
    else { a.pins[n] = M.world(a.sk)[a.sk.at[n]].t.slice(); toast(`The ${name} is pinned: it stays put while you pose the rest`); }
    const box = $("#scHandles"); if (box) box.dataset.key = "";
    place();
  }
  // after any turn of a joint: the mirrored side, the pins, the limits, and the picture
  function afterJoint(a) {
    if (S.joint) mirrorLive(a, S.joint);
    applyPins(a, "", S.joint);
    limit(a); posed(a); draw(); jointLive(a);
  }
  // the chosen joint's sliders and number boxes kept up with a drag (without making the panel again)
  function jointLive(a) {
    const v = jointValues(a);
    if (!v) return;
    document.querySelectorAll("[data-sc-joint]").forEach(el => { const k = +el.dataset.scJoint; if (v[k] !== undefined && document.activeElement !== el) el.value = String(Math.round(v[k])); });
  }
  // the chosen joint's three values in degrees from the body pose's start: [bend, side to side, twist], or [bend] for an
  // elbow or knee
  function jointValues(a) {
    const n = S.joint, i = n && a?.sk?.at[n];
    if (i === undefined || i === null || !a.start0) return null;
    const q0 = a.start0.q[i], q = a.sk.q[i];
    if (!isPet(a) && M.limitOf(n)?.hinge) return [2 * Math.atan2(q[0] * (q[3] < 0 ? -1 : 1), Math.abs(q[3])) / deg];
    return M.swingTwist(M.qmul(M.conj(q0), q), M.boneFrame(a.sk, i)).map(x => x / deg);
  }
  function setJointValue(a, k, value) {
    const n = S.joint, i = a.sk.at[n];
    if (!isPet(a) && M.limitOf(n)?.hinge) { a.sk.q[i] = M.axisQ([1, 0, 0], value * deg); return; }
    const fr = M.boneFrame(a.sk, i), q0 = a.start0.q[i], v = M.swingTwist(M.qmul(M.conj(q0), a.sk.q[i]), fr);
    v[k] = value * deg;
    a.sk.q[i] = M.qmul(q0, M.fromSwingTwist(v, fr));
  }
  // the joint the rings are on, when there are rings to show
  function gizmoJoint() {
    if (S.tool !== "pose" || !S.view || S.playing || selSims().length !== 1 || !S.joint) return null;
    const a = act(selSims()[0]);
    if (!a?.sk || a.slot === undefined || a.rec.locked || a.busy || !a.start0 || a.shown) return null;
    const i = a.sk.at[S.joint];
    if (i === undefined || !jointsOf(a).some(([b]) => b === S.joint)) return null;
    return {a, i};
  }
  const ringsOwn = () => store.get("scRings", "own") !== "screen";
  // [key, axis in the Sim's space, name] for each ring
  function ringAxes(a, i, ax) {
    const q = M.world(a.sk)[i].q, L = jointLabels(S.joint);
    if (!isPet(a) && M.limitOf(S.joint)?.hinge) return [["b1", M.qrot(q, [1, 0, 0]), "Bend"]];
    if (!ringsOwn()) return [["b1", ax.r, "Tip towards or away from you"], ["b2", ax.d, "Turn left or right"]];
    // (the bends' rings as the joint is without its twist, so each ring moves its own slider however it's twisted)
    const fr = M.boneFrame(a.sk, i), p = a.sk.parent[i], P = p < 0 ? [0, 0, 0, 1] : M.world(a.sk)[p].q, q0 = a.start0.q[i];
    const v = M.swingTwist(M.qmul(M.conj(q0), a.sk.q[i]), fr), bent = M.qmul(M.qmul(P, q0), M.fromSwingTwist([v[0], v[1], 0], fr));
    return [["a", M.qrot(q, fr.a), L[2]], ["b1", M.qrot(bent, fr.b1), L[0]], ["b2", M.qrot(bent, fr.b2), L[1]]];
  }
  let gz = null;   // (the ring drag under way)
  function gizmo() {
    const svg = $("#scGizmo");
    if (!svg) return;
    if (!svg.dataset.wired) wireGizmo(svg);
    const g = gizmoJoint();
    if (!g) { if (svg.firstChild || !svg.hasAttribute("hidden")) { svg.innerHTML = ""; svg.setAttribute("hidden", ""); } return; }
    const {a, i} = g, c = M.world(a.sk)[i].t, ax = camAxes(a, c);
    if (!ax) { svg.innerHTML = ""; svg.setAttribute("hidden", ""); return; }
    const R = RING_PX * ax.mpp, cx = ax.at.x, cy = ax.at.y, list = ringAxes(a, i, ax), hinge = list.length === 1;
    const ring = axis => {
      const u0 = Math.abs(axis[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], u = M.unit(M.cross(axis, u0)), v = M.cross(axis, u), pts = [];
      for (let k = 0; k <= 64; k++) { const t = k / 64 * 2 * Math.PI; pts.push(projectOf(a, M.add(c, M.add(M.scale(u, R * Math.cos(t)), M.scale(v, R * Math.sin(t)))))); }
      let front = "", back = "";
      for (let k = 0; k < 64; k++) {
        const p = pts[k], q = pts[k + 1];
        if (!p || !q) continue;
        const s = `M${p.x.toFixed(1)} ${p.y.toFixed(1)}L${q.x.toFixed(1)} ${q.y.toFixed(1)}`;
        if ((p.depth + q.depth) / 2 <= ax.at.depth) front += s; else back += s;
      }
      return [front, back];
    };
    let html = hinge ? "" : `<circle class="sc-gz-ball" data-ring="ball" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${(RING_PX * 0.78).toFixed(1)}"><title>Drag to turn it any way</title></circle>`
      + `<g class="sc-gz-ring" data-ring="view"><title>Turn it round, facing you</title><circle class="hit" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${(RING_PX * 1.25).toFixed(1)}"/><circle class="front sc-gz-view" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${(RING_PX * 1.25).toFixed(1)}"/></g>`;
    for (const [key, axis, label] of list) {
      const [front, back] = ring(axis);
      html += `<g class="sc-gz-ring${gz?.ring === key ? " on" : ""}" data-ring="${key}" style="--ring:${RING_COLOURS[key]}"><title>${esc(label)}</title><path class="hit" d="${front}${back}"/><path class="back" d="${back}"/><path class="front" d="${front}"/></g>`;
    }
    if (gz?.label) html += `<text class="sc-gz-read" x="${(cx + RING_PX * 1.35).toFixed(1)}" y="${(cy - RING_PX).toFixed(1)}">${esc(gz.label)}</text>`;
    svg.innerHTML = html; svg.removeAttribute("hidden");   // (an svg has no hidden property, only the attribute)
    const name = (isPet(a) ? PET_JOINT_NAME : JOINTS_BY_NAME)[S.joint] || S.joint;
    svg.setAttribute("aria-label", `${name}: drag a ring to turn it; the arrow keys, [ and ] turn it from the keyboard`);
  }
  function wireGizmo(svg) {
    svg.dataset.wired = "1";
    const at = e => { const r = svg.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    svg.addEventListener("pointerdown", e => {
      const el = e.target.closest?.("[data-ring]"), g = gizmoJoint();
      if (!el || !g || gz || e.button > 0) return;
      e.preventDefault(); e.stopPropagation();
      const k = selSims()[0];
      if (!dragStart(["s" + k], "gizmo:" + k)) return;
      const {a, i} = g, c = M.world(a.sk)[i].t, ax = camAxes(a, c);
      if (!ax) { dragEnd(); return; }
      try { svg.setPointerCapture(e.pointerId); } catch {}
      svg.focus({preventScroll: true});
      const [px, py] = at(e), ring = el.dataset.ring, R = RING_PX * ax.mpp;
      const axis = ring === "view" ? ax.f : ring === "ball" ? null : ringAxes(a, i, ax).find(x => x[0] === ring)?.[1];
      gz = {ring, a, i, ax, axis, start: a.sk.q[i].slice(), total: 0, last: [px, py], label: "",
            own: ringsOwn() && ["a", "b1", "b2"].includes(ring) && !(!isPet(a) && M.limitOf(S.joint)?.hinge), vals: jointValues(a)};
      if (axis) {
        const u0 = Math.abs(axis[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], u = M.unit(M.cross(axis, u0)), v = M.cross(axis, u);
        if (Math.abs(M.dot(axis, ax.f)) > 0.35) {   // (a ring facing you: dragged round its middle, like a dial)
          const s0 = projectOf(a, M.add(c, M.scale(u, R))), s1 = projectOf(a, M.add(c, M.qrot(M.axisQ(axis, 0.05), M.scale(u, R))));
          const ang = s => Math.atan2(s.y - ax.at.y, s.x - ax.at.x);
          gz.mode = "spin"; gz.sign = s0 && s1 && M.wrap(ang(s1) - ang(s0)) < 0 ? -1 : 1; gz.prev = Math.atan2(py - ax.at.y, px - ax.at.x);
        } else {   // (a ring seen edge on: dragged along it where it was grabbed)
          let best = null, bd = Infinity;
          for (let t = 0; t < 64; t++) {
            const th = t / 64 * 2 * Math.PI, off = M.add(M.scale(u, R * Math.cos(th)), M.scale(v, R * Math.sin(th))), s = projectOf(a, M.add(c, off));
            if (s && Math.hypot(s.x - px, s.y - py) < bd) { bd = Math.hypot(s.x - px, s.y - py); best = {off, s}; }
          }
          const s1 = best && projectOf(a, M.add(c, M.qrot(M.axisQ(axis, 0.05), best.off)));
          const sv = s1 ? [(s1.x - best.s.x) / 0.05, (s1.y - best.s.y) / 0.05] : [1, 0], sl = Math.hypot(...sv) || 1;
          gz.mode = "slide"; gz.dir = [sv[0] / sl, sv[1] / sl]; gz.perRad = Math.max(sl, RING_PX * 0.35);
        }
      } else {   // (the ball: which way each of the screen's lines turns the front of the joint)
        const front = M.scale(ax.f, -R), s0 = projectOf(a, M.add(c, front));
        const sgn = (ln, y) => { const s1 = projectOf(a, M.add(c, M.qrot(M.axisQ(ln, 0.05), front))); return s0 && s1 && (y ? s1.y - s0.y : s1.x - s0.x) < 0 ? -1 : 1; };
        gz.sx = sgn(ax.d, false); gz.sy = sgn(ax.r, true);
      }
      gizmo();
    });
    svg.addEventListener("pointermove", e => {
      if (!gz) return;
      const [px, py] = at(e), dx = px - gz.last[0], dy = py - gz.last[1], fine = e.ctrlKey ? 0.25 : 1, {a, i} = gz;
      gz.last = [px, py];
      if (!a.sk || a.sk.at[S.joint] !== i) return;
      if (gz.ring === "ball") {
        M.turnWorld(a.sk, i, gz.ax.d, gz.sx * dx * 0.5 * deg * fine); M.turnWorld(a.sk, i, gz.ax.r, gz.sy * dy * 0.5 * deg * fine);
      } else {
        if (gz.mode === "spin") { const an = Math.atan2(py - gz.ax.at.y, px - gz.ax.at.x); gz.total += gz.sign * M.wrap(an - gz.prev) * fine; gz.prev = an; }
        else gz.total += (dx * gz.dir[0] + dy * gz.dir[1]) / gz.perRad * fine;
        const ang = e.shiftKey ? Math.round(gz.total / (15 * deg)) * 15 * deg : gz.total;
        if (gz.own) { const k = {b1: 0, b2: 1, a: 2}[gz.ring]; a.sk.q[i] = gz.start.slice(); setJointValue(a, k, gz.vals[k] + ang / deg); }
        else { a.sk.q[i] = gz.start.slice(); M.turnWorld(a.sk, i, gz.axis, ang); }
        gz.label = `${ang >= 0 ? "+" : "−"}${Math.abs(Math.round(ang / deg))}°`;
      }
      afterJoint(a);
    });
    const up = () => { if (!gz) return; gz = null; dragEnd(); gizmo(); };
    svg.addEventListener("pointerup", up);
    svg.addEventListener("pointercancel", up);
    svg.addEventListener("lostpointercapture", up);
    svg.addEventListener("keydown", e => {
      const g = gizmoJoint();
      if (!g || e.ctrlKey || e.metaKey || e.altKey) return;
      const {a} = g, k = selSims()[0], hinge = !isPet(a) && M.limitOf(S.joint)?.hinge, by = e.shiftKey ? 1 : 5;
      const turn = {ArrowUp: [0, by], ArrowDown: [0, -by], ArrowRight: [1, by], ArrowLeft: [1, -by], "]": [2, by], "[": [2, -by]}[e.key];
      if (turn) {
        e.preventDefault(); e.stopPropagation();
        if (hinge && turn[0] !== 0) return;
        if (dragStep?.kind !== "key:" + k && !dragStart(["s" + k], "key:" + k)) return;
        const v = jointValues(a);
        setJointValue(a, turn[0], (v[turn[0]] || 0) + turn[1]);
        afterJoint(a);
        clearTimeout(keyStepT); keyStepT = setTimeout(dragEnd, 700);
        return;
      }
      if (e.key === "r" || e.key === "R") { e.preventDefault(); e.stopPropagation(); return resetJoint(); }
      if (e.key === "q" || e.key === "Q") { e.preventDefault(); e.stopPropagation(); store.set("scRings", ringsOwn() ? "screen" : "own"); gizmo(); return sideAndTop(); }
      if (e.key === "PageUp" || e.key === "PageDown") {   // (up the body to the joint before, or down to the next)
        e.preventDefault(); e.stopPropagation();
        const names = jointsOf(a).map(([b]) => b).filter(b => a.sk.at[b] !== undefined), i = a.sk.at[S.joint];
        let n = null;
        if (e.key === "PageUp") { for (let p = a.sk.parent[i]; p >= 0 && !n; p = a.sk.parent[p]) if (names.includes(a.sk.names[p])) n = a.sk.names[p]; }
        else n = names.find(b => { for (let p = a.sk.parent[a.sk.at[b]]; p >= 0; p = a.sk.parent[p]) { if (p === i) return true; if (names.includes(a.sk.names[p])) return false; } return false; });
        if (n) { S.joint = n; S.rtab = "pose"; sideAndTop(); requestAnimationFrame(() => $("#scGizmo")?.focus({preventScroll: true})); }
      }
    });
  }
  async function resetJoint() {
    const g = gizmoJoint() || (() => { const k = selSims()[0], a = act(k); return a?.sk && S.joint && a.sk.at[S.joint] !== undefined ? {a, i: a.sk.at[S.joint]} : null; })();
    if (!g?.a.start0) return;
    const k = selSims()[0];
    await change(["s" + k], () => { g.a.sk.q[g.i] = g.a.start0.q[g.i].slice(); applyPins(g.a); limit(g.a); });
    posed(g.a); draw(); sideAndTop();
  }
  async function mirrorJoint() {
    const k = selSims()[0], a = act(k), n = S.joint;
    if (!a?.sk || !a.start0 || !/^[lr]_/.test(n || "")) return;
    const base = n.slice(2), other = (n[0] === "l" ? "r" : "l") + "_" + base;
    if (a.sk.at[other] === undefined) return;
    await change(["s" + k], () => {
      M.mirror(a.sk, a.start0, n[0], [base]);   // (any bone with a left and a right, a pet's ears too, mirrored in the body's own space)
      applyPins(a); limit(a);
    });
    posed(a); draw(); sideAndTop();
    toast(`${(isPet(a) ? PET_JOINT_NAME : JOINTS_BY_NAME)[other] || "The other side"} posed the same way`);
  }

  // ---------------------------------------------------------------- two Sims together
  const pieceFor = where => S.items.find(it => it.slots.length > 1 && it.use === (where === "sofa" ? "sit" : "bed") && !it.rec.hidden);
  // (0.36) with a child or toddler: the game's own halves for their ages (studio_server.KID_PAIRS, asked for once), the
  // older Sim leading. [key, label, dist, "ab", {kid: true, swap: the second selected leads}]; null for two teens or
  // older (their own list below), [] where there's nothing for these two.
  const AGE_CODE = {Baby: 5, Toddler: 0, Child: 1, Teen: 2, "Young Adult": 3, Adult: 3, Elder: 4};
  const BABY_POSES = {stand: "Lying awake", "b-sleep": "Asleep", "b-cry": "Crying"};   // (0.95: face3d BABY_STANCES)
  const ageCode = a => AGE_CODE[a?.rec?.age || a?.sim?.age];
  const grown = c => c >= 2 && c <= 4;   // (teen, adult or elder; a baby is 5)
  const sexOf = a => a?.sim?.gender === "Female" ? "f" : "m";
  const KID_KINDS = {a2c: [[2, 3, 4], [1]], c2c: [[1], [1]], a2p: [[2, 3, 4], [0]], c2p: [[1], [0]], p2p: [[0], [0]], a2b: [[2, 3, 4], [5]]};   // (0.95: a2b, a baby)
  const kidKind = (x, y) => Object.keys(KID_KINDS).find(k => KID_KINDS[k][0].includes(x) && KID_KINDS[k][1].includes(y));
  // (0.37) a pet's skeleton letter (face3d.pet_letter: d large dog, l small dog, f cat, w puppy, k kitten), from the
  // skeleton the pet is drawn on (checked: each pet skeleton's top bone is named for its file, "luskel" and so on)
  const petLetter = a => (/^([dlfwk])uskel$/.exec(a?.sk?.names?.[0] || "") || [])[1];
  function loadKidPairs() {   // (the lists of interactions with children, toddlers and pets, asked for once)
    S.kidPairs = []; S.kidPairsErr = "";
    api("/api/studio/kidpairs.json").then(r => { if (!r?.pairs) throw new Error(r?.error || "the tracker didn't send them"); S.kidPairs = r.pairs; S.petPairs = r.pets || []; })
      .catch(e => { S.kidPairs = false; S.kidPairsErr = `Couldn't get the interactions for children and pets: ${lc(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; })
      .finally(() => { if (S.open) sideAndTop(); });
  }
  function kidPairsFor(a, b) {
    if (!a?.sim || !b?.sim || (isPet(a) && isPet(b))) return [];
    if (isPet(a) || isPet(b)) {   // (0.37: a teen or older with a pet; the Sim leads)
      const sim = isPet(a) ? b : a, pet = isPet(a) ? a : b, l = petLetter(pet);
      if (!l || !grown(ageCode(sim))) return [];
      if (S.kidPairs === false) return [];
      if (!S.kidPairs) { loadKidPairs(); return []; }
      return (S.petPairs || []).filter(p => p[2].includes(l)).map(([k, lab, , d]) => [k, lab, d, "ab", {kid: true, pet: l, swap: isPet(a)}]);
    }
    const x = ageCode(a), y = ageCode(b);
    if (x === undefined || y === undefined) return [];
    if (grown(x) && grown(y)) return null;   // (two teens or older: face3d's list, with Studio's few beside it: extraPairsFor)
    if (S.kidPairs === false) return [];   // (couldn't be had: said once, asked again when Scene opens again)
    if (!S.kidPairs) { loadKidPairs(); return []; }
    const kind = kidKind(x, y) || kidKind(y, x), swap = !kidKind(x, y);
    return S.kidPairs.filter(p => p[2] === kind && (p[3] !== "crib" || cribFor(p[0], swap ? a : b) >= 0)).map(([k, lab, , d]) => [k, lab, d, "ab", {kid: true, swap}]);
  }
  // (1.05, Part 5, R5) the crib a hand-over or tuck-in happens at: the one the baby lies in, or for putting them in, the
  // first crib nobody lies in; -1 if there's none
  const cribIn = a => (k => S.items[k]?.use === "crib" && !S.items[k].rec.hidden ? k : -1)(a?.rec?.seat?.item);
  const cribFor = (key, baby) => key === "cribput"
    ? (cribIn(baby) >= 0 ? -1 : S.items.findIndex((it, k) => it.use === "crib" && !it.rec.hidden && it.slots.length && !S.actors.some(x => x.rec?.seat?.item === k)))
    : cribIn(baby);
  // (0.38) two teens or older: Studio's own few (the photo booth's poses, playing in bed) beside face3d's list
  function extraPairsFor(a, b) {
    if (!a?.sim || !b?.sim || isPet(a) || isPet(b) || !(grown(ageCode(a)) && grown(ageCode(b)))) return [];
    if (S.kidPairs === false) return [];
    if (!S.kidPairs) { loadKidPairs(); return []; }
    return S.kidPairs.filter(p => p[2] === "a2a" && (!["sofa", "bed"].includes(p[3]) || pieceFor(p[3]))).map(([k, lab, , d]) => [k, lab, d, "ab", {kid: true, swap: false}]);
  }
  // (0.41: one of Studio's in place of face3d's of the same name: the headlock, kept above the floor and reaching)
  const pairsFor = (a, b) => kidPairsFor(a, b) || (ex => [...adultPairsFor(a, b).filter(p => !ex.some(e => e[0] === p[0])), ...ex])(extraPairsFor(a, b));
  const adultPairsFor = (a, b) => (a?.rec?.age || b?.rec?.age || isKid(a) || isKid(b) ? [] : a?.stage?.pairs || []).filter(([k, , d, r]) => r.includes("a") && (typeof d !== "string" || !["sofa", "bed"].includes(d) || pieceFor(d))
    && (b?.stage?.pairs || []).some(p => p[0] === k && p[3].includes("b")));
  // (1.04, 4a in game: two elders get no couple portrait pose; an elder with an adult can)
  const couplesFor = (a, b) => (a?.rec?.age || b?.rec?.age || isKid(a) || isKid(b) || hoodOf(a?.rec) !== hoodOf(b?.rec) || (ageCode(a) === 4 && ageCode(b) === 4) ? [] : a?.stage?.couples || []).filter(([k, , r]) => r.includes("a") && (b?.stage?.couples || []).some(p => p[0] === k && p[2].includes("b")));
  const frameReader = anim => {   // face3d.anim_frames: every bone's place in the room, anim.fps frames a second
    const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;
    const d = new Float32Array(bytes(anim.data)), nb = anim.bones.length;
    const morph = anim.morph && {names: anim.morph.names, data: new Float32Array(bytes(anim.morph.data))};
    return {fps: anim.fps, frames: anim.frames, once: anim.loop === false, tree: M.treeOf(anim),
      // (1.04) the frame it's at after ms: a one-off holds its last (as the game does), a loop goes round
      frameAt: ms => anim.loop === false ? Math.min(ms * anim.fps / 1000, anim.frames - 1) : (ms * anim.fps / 1000) % anim.frames,
      bonesAt: at => {
      const f0 = Math.floor(at) % anim.frames, f1 = (f0 + 1) % anim.frames, w = at - Math.floor(at), bones = [];
      anim.bones.forEach((b, k) => {
        const o = 7 * (f0 * nb + k), p = 7 * (f1 * nb + k);
        const dt = d[o] * d[p] + d[o + 1] * d[p + 1] + d[o + 2] * d[p + 2] + d[o + 3] * d[p + 3], sg = dt < 0 ? -1 : 1;
        const q = [0, 1, 2, 3].map(c => d[o + c] * (1 - w) + sg * d[p + c] * w), n = Math.hypot(...q) || 1;
        bones[b] = {q: q.map(c => c / n), t: [4, 5, 6].map(c => d[o + c] * (1 - w) + d[p + c] * w)};
      });
      return bones;
    }, faceAt: at => {
      if (!morph) return null;
      const f0 = Math.floor(at) % anim.frames, f1 = (f0 + 1) % anim.frames, w = at - Math.floor(at), k = morph.names.length, out = {};
      morph.names.forEach((nm, j) => { out[nm] = morph.data[f0 * k + j] * (1 - w) + morph.data[f1 * k + j] * w; });
      return out;
    }};
  };
  // (1.04) what a Sim shows now, for the next animation to fade in from: the moment being played, else its pose
  const shownBones = a => a?.shown?.bones || (a?.sk ? M.bonesOf(a.sk, M.world(a.sk)) : null);
  // (1.06 review) bones are drawn from where the Sim stands, so a fade from what they showed before would be drawn in
  // their new place if a change moved them (the baby put in the crib, the carrier turned): left out for anyone moved
  const spotOf = a => a?.rec ? JSON.stringify([a.rec.place, a.rec.seat || null]) : "";
  const spotsOf = who => new Map(who.filter(Boolean).map(a => [a, spotOf(a)]));
  const unmoved = (m, spots) => { for (const a of [...m.keys()]) if (spots.get(a) !== spotOf(a)) m.delete(a); return m; };
  // (1.04) Sims faded from the moment they were shown at back to their own poses, over the game's 233 ms
  let fading = null;
  function fadeBack(who, held) {
    const t0 = performance.now(), me = fading = {raf: 0};
    const tick = now => {
      if (fading !== me || S.playing || !S.open || !S.view) return;
      const w = (now - t0) / M.FADE_MS;
      for (const a of who) {
        if (!a.sk || a.slot === undefined || !held.get(a)) continue;
        const sk = a.rec.look ? looking(a) : a.sk;
        S.view.poseActor(a.slot, M.fadePose(held.get(a), M.bonesOf(sk, M.world(sk)), w, M.treeOfSk(sk)));
      }
      const c = cam();
      S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);
      if (w < 1) me.raf = requestAnimationFrame(tick);
      else { fading = null; who.forEach(posed); }
    };
    me.raf = requestAnimationFrame(tick);
  }
  function stopPlay(fade = false) {
    if (fading) { cancelAnimationFrame(fading.raf); fading = null; }
    if (!S.playing) return;
    cancelAnimationFrame(S.playing.raf);
    const was = S.playing; S.playing = null; S.gameFront = false;   // (0.74: the next play asks afresh)
    const held = new Map(was.who.map(a => [a, (was.move || was.key || was.gd) && a.shown?.bones])), spots = spotsOf(was.who);
    soundsOff(was);
    if (was.refVid) { was.refVid.pause(); was.refVid.remove(); }
    if (was.record) { try { was.record.stop(); } catch {} }
    if (was.rec && was.rec.state !== "inactive") { try { was.rec.stop(); } catch {} }
    if (was.after) { was.after(); unmoved(held, spots); }   // (1.05: where a crib's hand-over leaves them)
    for (const a of was.who) { a.shown = null; posed(a); express(a); }
    if (was.who.some(a => a.pairProp)) {   // (1.04: the pillow put away with the pair)
      for (const a of was.who) a.pairProp = null;
      syncHeld().then(() => { if (S.open && !S.playing) render(); });
    }
    if (fade && !was.timeline) fadeBack(was.who, held);
    if (was.timeline) { S.playCam = null; scrub(S.time); sideAndTop(); }
    if (Q.redo) { Q.redo = false; setTimeout(() => { if (S.open && !S.playing) render(); }, 0); }   // (0.33: Auto's simpler drawing, now)
  }
  const PAIR_PROPS = new Set(["pillow"]);   // (face3d.PAIR_OBJECTS' keys)
  async function playPair(key) {
    let [i, j] = selSims();
    const info = pairsFor(act(i), act(j)).find(p => p[0] === key);
    if (!info || !S.view) return;
    if (info[4]?.swap) [i, j] = [j, i];   // (0.36: the older one leads, as the game's halves are made)
    const A = act(i), B = act(j);
    const from = new Map([A, B].map(x => [x, shownBones(x)])), spots = spotsOf([A, B]);   // (1.04: each fades in from what it showed)
    let got;
    await change(["s" + i, "s" + j, "bg"], async () => {
      busy(`Getting ${A.sim.first} and ${B.sim.first} ready`);
      try {
        const ha = hoodOf(A.rec), hb = hoodOf(B.rec);   // (0.22: from two neighbourhoods, Studio's own route; only their ages and sexes count)
        got = await api(info[4]?.pet ? `/api/studio/kidpair.json?${new URLSearchParams({pair: key, aa: ageCode(A), sa: sexOf(A), pet: info[4].pet})}`
          : info[4]?.kid ? `/api/studio/kidpair.json?${new URLSearchParams({pair: key, aa: ageCode(A), sa: sexOf(A), ab: ageCode(B), sb: sexOf(B)})}`
          : ha === hb ? `/api/face3d/${encodeURIComponent(ha)}/pair.json?pair=${encodeURIComponent(key)}&a=${A.sim.guid}&b=${B.sim.guid}`
          : `/api/studio/pair.json?${new URLSearchParams({pair: key, a: A.sim.guid, ha, b: B.sim.guid, hb})}`);
        if (got?.error || !got?.a || !got?.b) throw new Error(got?.error || "the animation couldn't be read");
      } catch (e) { got = null; S.err = `Couldn't play that: ${(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; return; }
      finally { busy(""); }
      if (act(i) !== A || act(j) !== B) { got = null; return; }   // (the scene changed meanwhile)
      S.scene.pair = key;
      // (1.04, part D) what each of them holds (the pillow), tied to their hand as a use's pieces are
      A.pairProp = B.pairProp = null;
      if (PAIR_PROPS.has(key) && !info[4]?.pet) {
        await Promise.all([[A, "a"], [B, "b"]].map(async ([x, who]) => {
          try {
            const r = await api(`/api/studio/pairprop.json?${new URLSearchParams({pair: key, who, age: ageCode(x), sex: sexOf(x)})}`);
            if (r?.pieces?.length) x.pairProp = {key: `pair-${key}`, label: r.label, pieces: r.pieces};
          } catch {}   // (drawn without it: the hands still hold where it would be)
        }));
      }
      if (A.held || B.held || A.pairProp || B.pairProp) { await loadHeld(A); await loadHeld(B); }
      const pa = simRec(i).place, t = pa.turn || 0;
      if (info[2] === "crib") {   // (1.05: the carrier at the crib's route node, facing it; the baby's half is in the carrier's frame)
        const k = cribFor(key, B), it = S.items[k], o = got.crib;
        if (!it || !o) { got = null; S.err = "Couldn't play that: the crib isn't there any more. Try again."; return; }
        const p = it.rec.place, tt = p.turn || 0, c = Math.cos(tt), sn = Math.sin(tt);
        const spot = {x: p.x + c * o[0] - sn * o[1], y: p.y + sn * o[0] + c * o[1], turn: tt + o[3]};
        simRec(i).seat = null; Object.assign(simRec(i).place, spot);
        if (key === "cribput") { simRec(j).seat = {item: k, slot: 0}; simRec(j).stance = "u-cribawake"; }   // (where they'll be after)
        // (lifting out: still in the crib until the clip ends, so Stop or a reload partway leaves them there; me.after)
        if (key !== "cribtuck") { simRec(j).with = ""; act(j).pending = null; }
        Object.assign(simRec(j).place, spot);
      } else if (info[2] === "sofa" || info[2] === "bed") {
        const it = pieceFor(info[2]), s0 = it.slots[0], s1 = it.slots[1];
        const o = info[2] === "sofa" ? s0 : [(s0[0] + s1[0]) / 2, (s0[1] + s1[1]) / 2, 0, s0[3]];
        const p = it.rec.place, tt = p.turn || 0, c = Math.cos(tt), sn = Math.sin(tt);
        const spot = {x: p.x + c * o[0] - sn * o[1], y: p.y + sn * o[0] + c * o[1], turn: tt + o[3]};
        simRec(i).seat = simRec(j).seat = null;
        Object.assign(simRec(i).place, spot); Object.assign(simRec(j).place, spot);
      } else {
        const dd = typeof got.dist === "number" ? got.dist : info[2];
        Object.assign(simRec(j).place, info[2] === "shared" || info[2] === "carried" ? {...pa} : {x: pa.x - dd * Math.sin(t), y: pa.y + dd * Math.cos(t), turn: M.wrap(t + Math.PI)});
      }
    });
    if (!got || !S.open) return sideAndTop();
    unmoved(from, spots);   // (1.06 review: the baby taken to the carrier's spot doesn't fade from lying in the crib)
    render();
    const runs = [[A, frameReader(got.a)], [B, frameReader(got.b)]], t0 = performance.now();
    const me = S.playing = {who: [A, B], raf: 0, key, loopMs: Math.max(...runs.map(([, r]) => r.frames / r.fps)) * 1000};
    if (info[2] === "crib") {
      // (1.05) the baby back in the crib when it stops (put in, tucked in); a hand-over played to its end leaves the
      // carrier turned as the clip does (half round, to walk away), and lifting out goes on into carrying them
      me.after = () => {
        const ended = performance.now() - t0 >= me.loopMs;
        if (key === "cribget" && ended) { simRec(j).seat = null; simRec(j).stance = ""; S.dirty = true; }   // (out, where the clip left them)
        else seatPlace(j);
        if (got.turned && key !== "cribtuck" && ended) { simRec(i).place.turn = M.wrap((simRec(i).place.turn || 0) + got.turned); S.dirty = true; }
        // (the baby's own pose for where they are now, in the crib or out of it, fetched as choosing a use does)
        if (key !== "cribtuck") setTimeout(() => { if (S.open && !S.playing) refresh(); }, 0);
      };
      if (key === "cribget") {
        me.then = "bcarry";
        api(`/api/studio/kidpair.json?${new URLSearchParams({pair: "bcarry", aa: ageCode(A), sa: sexOf(A), ab: ageCode(B), sb: sexOf(B)})}`).catch(() => {});   // (ready for then)
      }
    }
    place(); sideAndTop();
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      if (me.then && now - t0 >= me.loopMs) {   // (goes on only while the same two are chosen; otherwise it stops there)
        const sel = selSims(), same = sel.length === 2 && sel.every(k => k === i || k === j);
        // (1.06 review: one that can't start, where nothing is fetched, stops this one, rather than leave it playing
        // with nothing moving; one that starts stops it itself, its Undo step taking the scene as this one leaves it)
        if (same) playPair(me.then).finally(() => { if (S.playing === me) { stopPlay(); sideAndTop(); } }); else stopPlay();
        return;
      }
      for (const [x, r] of runs) {
        const ms = now - t0, at = r.frameAt(ms), face = r.faceAt(at), fadeMs = M.fadeMs(r.frames * 1000 / r.fps);
        let bones = r.bonesAt(at);
        if (from.get(x) && ms < fadeMs) bones = M.fadePose(from.get(x), bones, ms / fadeMs, r.tree);
        if (face && x.slot !== undefined) S.view.express(face, x.slot);
        if (x.slot !== undefined) S.view.poseActor(x.slot, bones);
        x.shown = {bones, face};
      }
      const c = cam();
      if (!S.gameFront || me.rec) S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);   // (a recording keeps drawing)
      me.raf = requestAnimationFrame(tick);
    };
    me.raf = requestAnimationFrame(tick);
  }
  async function couplePose(key) {
    const [i, j] = selSims(), ga = simRec(i).guid, gb = simRec(j).guid;
    // (anyone either of them was in a couple pose with before is let go: no half couple left behind)
    const old = S.scene.sims.map((x, k) => k !== i && k !== j && (x.with === ga || x.with === gb) && /^c-/.test(x.stance || "") ? k : -1).filter(k => k >= 0);
    await change(["s" + i, "s" + j, "bg", ...old.map(k => "s" + k)], async () => {
      for (const k of old) { simRec(k).stance = ""; simRec(k).with = ""; act(k).pending = null; }
      S.scene.couple = key;
      const a = simRec(i), b = simRec(j);
      if (key) { a.seat = null; b.seat = null; }
      a.stance = key ? `c-${key}-a` : ""; b.stance = key ? `c-${key}-b` : "";
      a.with = key ? b.guid : ""; b.with = key ? a.guid : "";
      // (1.04, R8 and the 4a in-game check) as the game stands a couple portrait: the second Sim 0.7 m to the first
      // one's left, facing the same way, each half played as made
      const t = a.place.turn || 0;
      if (key) Object.assign(b.place, {x: a.place.x - GAP * Math.cos(t), y: a.place.y - GAP * Math.sin(t), turn: t});
      else Object.assign(b.place, {x: a.place.x - GAP, y: a.place.y, turn: a.place.turn});
      delete a.oneSpot; delete b.oneSpot;
      act(i).pending = act(j).pending = null;
      await refresh();
    });
    sideAndTop();
  }
  function seatPlace(i) {
    const r = simRec(i), it = S.items[r.seat?.item], sl = it?.slots?.[r.seat?.slot];
    if (!it) { r.seat = null; return; }
    if (!sl) return;   // (its drawing isn't here yet)
    const p = it.rec.place, t = p.turn || 0, c = Math.cos(t), sn = Math.sin(t);
    Object.assign(r.place, {x: p.x + c * sl[0] - sn * sl[1], y: p.y + sn * sl[0] + c * sl[1], turn: t + sl[3]});
  }

  // ---------------------------------------------------------------- adding and taking away
  function freeSpot() {   // the next place along the row, to the right of everyone already there
    const xs = S.scene.sims.map(r => r.place.x);
    return {x: xs.length ? Math.min(...xs) - GAP : 0, y: 0, turn: 0};
  }
  async function addSims(guids, hood = S.scene.hood) {
    hood ||= S.scene.hood;
    try { await hoodData(hood); } catch (e) { return toast(`Couldn't open ${hoodLabel(hood)}: ${(e.message || "it didn't answer").replace(/\.$/, "")}. Try again.`, true); }
    const fresh = guids.filter(g => !S.scene.sims.some(r => sameSim(r, g, hood)));
    if (!fresh.length) return toast(guids.length > 1 ? "They're all in the scene already." : "They're in the scene already.");
    if (S.scene.sims.length + fresh.length > 64) return toast("Couldn't add them: a scene holds up to 64 Sims. Remove one and try again.", true);
    if (!await change(["sims"], async () => {
      for (const g of fresh) {
        const s = whoOf(g, hood);
        const rec = {guid: g, name: s ? fullName(s) : "", stance: "", with: "", expr: "", hands: "", seat: null, place: freeSpot(), pose: null, hidden: false, locked: false, ghost: s?.dead ? "oldage" : ""};
        if (hood !== S.scene.hood) rec.hood = hood;
        S.scene.sims.push(rec); S.actors.push(newActor(rec));
      }
      selectNew(fresh.map(g => "s" + S.scene.sims.findIndex(r => sameSim(r, g, hood))).slice(0, S.arriving ? 64 : 2));
      await refresh();
    })) return;
    if (S.scene.sims.length === fresh.length) { render(); fit(); }
    sideAndTop();
    return true;   // (0.35: someone was added)
  }
  // (Part 7, round 2) Sims just added are selected at once, listed as getting ready while they load, with Together
  // open for two or more; Undo and other changes wait until they're in (change holds the scene meanwhile). Arriving
  // together from Faces or Babies (S.arriving), each one joins the selection.
  function selectNew(refs) {
    if (!refs.length) return;
    // (round 2 review) during an arrival each one joins what this set last, unless the player has chosen meanwhile
    if (S.arriving && S.arriveSel && S.sel.join() !== S.arriveSel) return sideAndTop();
    S.sel = S.arriving ? [...new Set([...S.sel, ...refs])] : refs; S.lotSel = null;
    if (S.arriving) S.arriveSel = S.sel.join();
    if (S.sel.length > 1) S.rtab = "together";
    S.tabSig = S.sel.join() + "|";
    S.actors.forEach(a => { if (!a.stage && !a.err) a.busy = true; });   // (listed as "Getting ready" straight away)
    sideAndTop();
    S.actors.forEach(a => { if (!a.stage && !a.err) a.busy = false; });
  }
  // (a Sim still being fetched: shown as getting ready, with nothing to change yet)
  const loading = a => !!a && !a.stage && !a.err && (a.busy || !!S.held);
  const furniture = () => [...F3D_OBJECTS, ["crib", "Crib"]];   // (1.04, part D: a baby lies in the crib; not in the tracker's photo studio)
  // a piece added to the scene: behind the Sims, by its middle
  const MAX_PIECES = 64;
  async function newItem(key, model = "") {
    if (S.scene.items.length >= MAX_PIECES) { toast(`A scene holds up to ${MAX_PIECES} pieces of furniture.`, true); return null; }
    const label = (furniture().find(o => o[0] === key) || [key, key])[1];
    const rec = {key, label, place: {x: 0, y: 0, turn: 0}, hidden: false, locked: false, ...(model ? {model} : {})};   // (0.43: a style of its own)
    S.scene.items.push(rec);
    const it = {key, rec, stage: null, use: "", slots: [], label, err: "", slot: undefined};
    S.items.push(it);
    busy(`Fetching the ${label.toLowerCase()}`);
    await loadItem(it);
    busy("");
    if (it.err) { S.scene.items.pop(); S.items.pop(); S.err = it.err; return null; }
    const b = pieceBox(it.stage), k = S.scene.items.length - 1, along = k ? (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 1.9 : 0;
    Object.assign(rec.place, {x: along - (b.x0 + b.x1) / 2, y: -0.75 - b.y1});
    return it;
  }
  // (G1) one Sim at every life stage they can be drawn at, in a row beside them, youngest on the left as you look
  async function throughAges(i) {
    const r = simRec(i), a = act(i);
    if (!a?.sim) return;
    if (r.kid) return kidAges(i);
    const own = a.sim.age === "Young Adult" ? "Adult" : a.sim.age;
    const have = new Set(S.scene.sims.filter(x => x.guid === r.guid).map(x => x.age || own));
    const missing = AGES.filter(k => !have.has(k));
    if (!missing.length) return toast("They're in the scene at every age already.");
    if (S.scene.sims.length + missing.length > 64) return toast("Couldn't add them: a scene holds up to 64 Sims. Remove one and try again.", true);
    if (!await change(["sims"], async () => {
      const at = AGES.indexOf(r.age || own), t = r.place.turn || 0;
      for (const k of missing) {
        const n = AGES.indexOf(k) - at;   // (+x is to the left as you look: younger ones to the left)
        const rec = {guid: r.guid, name: r.name, stance: "", with: "", expr: "", hands: "", seat: null, age: k === own ? "" : k,
                     place: {x: r.place.x - Math.cos(t) * n * GAP, y: r.place.y - Math.sin(t) * n * GAP, turn: t}, pose: null, hidden: false, locked: false, ghost: r.ghost || "", ...(r.photo ? {photo: r.photo} : {}), ...(r.hood ? {hood: r.hood} : {})};
        S.scene.sims.push(rec); S.actors.push(newActor(rec));
      }
      await refresh();
    })) return;
    render(); fit();
  }
  // (step 5) a possible child at every age the roll has, beside them, youngest on the left as you look
  async function kidAges(i) {
    const r = simRec(i), a = act(i), tw = r.kid.k[0], n = a.family?.ages?.length || 0;
    const have = new Set(S.scene.sims.filter(x => x.kid && x.kid.a === r.kid.a && x.kid.b === r.kid.b && (x.kid.ha || "") === (r.kid.ha || "") && (x.kid.hb || "") === (r.kid.hb || "") && x.kid.seed === r.kid.seed && x.kid.k[0] === tw).map(x => x.kid.k));
    const missing = [...Array(n).keys()].map(j => tw + j).filter(k => !have.has(k));
    if (!missing.length) return toast("They're in the scene at every age already.");
    if (S.scene.sims.length + missing.length > 64) return toast("Couldn't add them: a scene holds up to 64 Sims. Remove one and try again.", true);
    if (!await change(["sims"], async () => {
      const at = +r.kid.k.slice(1), t = r.place.turn || 0;
      for (const k of missing) {
        const d = +k.slice(1) - at, kid = {...r.kid, k};
        const rec = {guid: kidGuid(kid), name: "", stance: "", with: "", expr: "", hands: "", seat: null, kid,
                     place: {x: r.place.x - Math.cos(t) * d * GAP, y: r.place.y - Math.sin(t) * d * GAP, turn: t}, pose: null, hidden: false, locked: false};
        S.scene.sims.push(rec); S.actors.push(newActor(rec));
      }
      await refresh();
    })) return;
    render(); fit();
  }
  // a child's ID changes with its age or roll: anyone looking at them keeps looking
  const regard = (from, to) => S.scene.sims.forEach(x => { if (x.look === from) x.look = to; if (x.with === from) x.with = to; });
  // a child added from Babies (the roll as Babies has it) or another roll of the same parents
  const kidsAble = a => !!a?.sim && !isPet(a) && !isKid(a) && !a.sim.dead && /^(Young Adult|Adult|Elder|Teen)$/.test((a.rec.photo ? a.rec.age || a.sim.age : a.sim.age) || "");   // (0.68: photo Sims too, at the age shown: a photo of a child has no children)
  const parentId = a => a.rec.photo ? "p" + a.rec.photo : a.sim.guid;   // (a photo Sim as the child route knows them)
  // (0.22) another roll of two selected Sims' children, from any neighbourhoods
  async function theirChild() {
    const [i, j] = selSims(), A = act(i), B = act(j);
    if (!kidsAble(A) || !kidsAble(B)) return;
    const ha = hoodOf(A.rec), hb = hoodOf(B.rec);
    await addKids([{a: parentId(A), b: parentId(B), seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", outfit: "", oseed: 0, pin: "", carrier: "", twins: false, firstborn: "", k: "k1",
                    ...(ha !== S.scene.hood ? {ha} : {}), ...(hb !== S.scene.hood ? {hb} : {})}]);
    sideAndTop();
  }
  async function addKids(kids, at = null) {
    const fresh = kids.filter(k => !S.scene.sims.some(r => r.guid === kidGuid(k)));
    if (!fresh.length) return;
    if (S.scene.sims.length + fresh.length > 64) return toast("Couldn't add them: a scene holds up to 64 Sims. Remove one and try again.", true);
    await change(["sims"], async () => {
      for (const kid of fresh) {
        const rec = {guid: kidGuid(kid), name: "", stance: "", with: "", expr: "", hands: "", seat: null, place: at ? {...at} : freeSpot(), pose: null, hidden: false, locked: false, kid: {...kid}};
        S.scene.sims.push(rec); S.actors.push(newActor(rec));
      }
      if (S.arriving) selectNew(fresh.map(k => "s" + S.scene.sims.findIndex(r => r.guid === kidGuid(k))));
      await refresh();
    });
  }
  // (step 4b) the game's other styles of a kind of piece, asked for once
  const models = new Map();
  async function modelsOf(key) {
    if (!models.has(key)) models.set(key, api(`/api/studio/models?kind=${encodeURIComponent(key)}`).then(r => {
      if (!r.models?.length) models.delete(key);   // (the game's files not read yet: asked again next time)
      return r.models || [];
    }).catch(() => { models.delete(key); return []; }));
    return models.get(key);
  }
  // a kind's styles for the panel (the piece's Style, On furniture's cribs): null until they're here, then drawn again
  function styleList(key) {
    const got = S.styles?.[key];
    if (!got && !S.stylesAsked?.[key]) { (S.stylesAsked ||= {})[key] = 1; modelsOf(key).then(list => { if (list.length) (S.styles ||= {})[key] = list; else delete S.stylesAsked[key]; if (S.open && list.length) right(); }); }
    return got || null;
  }
  async function setModel(k, model) {
    const it = S.items[k];
    if (!it || (it.rec.model || "") === model) return;
    const was = {stage: it.stage, use: it.use, slots: it.slots, label: it.label}, wasModel = it.rec.model || "";
    if (!await change(["items", "sims"], async () => {
      try { await ready3d(); } catch (e) { if (e.message) S.err = `Couldn't change the style: ${e.message}. Try again.`; return; }
      it.rec.model = model; it.err = "";
      busy("Fetching that style");
      await loadItem(it);
      busy("");
      if (it.err) {
        S.err = `Couldn't change the style: ${it.err.replace(/^Couldn't add the [^:]*: /, "")}`;
        it.rec.model = wasModel; it.err = ""; Object.assign(it, was); return;
      }
      // (9) anyone on it keeps their seat if the new style has it, else takes a free one, else gets up
      const taken = new Set();
      S.scene.sims.forEach((r, i) => {
        if (r.seat?.item !== k) return;
        let sl = r.seat.slot < it.slots.length && !taken.has(r.seat.slot) ? r.seat.slot : it.slots.findIndex((_, n) => !taken.has(n));
        if (sl < 0) { r.seat = null; r.stance = ""; r.place.y = 0; act(i).pending = null; return; }
        taken.add(sl); r.seat.slot = sl; seatPlace(i);
      });
      await refresh();   // (anyone who got up stands again)
    })) return;
    render();
  }
  // a dining table with a chair at each side, facing it
  // (0.43) a sectional sofa: the game's sectional pieces (one of the sofa's styles each) side by side, an end at
  // either side; each stays its own piece, to move, turn or restyle
  const SECTIONALS = [["diner", "Diner"], ["jock", "Sporty"]];
  async function addSectional(kind = "diner") {
    if (S.scene.items.length + 4 > MAX_PIECES) return toast(`A scene holds up to ${MAX_PIECES} pieces of furniture.`, true);
    if (!await change(["items"], async () => {
      try { await ready3d(); } catch (e) { if (e.message) S.err = `Couldn't add the sectional sofa: ${lc(e.message).replace(/\.$/, "")}. Try again.`; return; }   // (its styles come from the game's files)
      const parts = ["endleft", "connector", "connector", "endright"], made = [];
      for (const p of parts) {
        const it = await newItem("sofa", `sofasectional${kind}${p}`);
        if (!it) break;
        made.push(it);
      }
      if (!made.length) return;
      // (one tile apart by their own middles, as the game's grid puts them: their footprints differ, an end's arm
      // narrower than a tile, so spacing them by footprint left gaps)
      const back = Math.max(...made.map(it => pieceBox(it.stage).y1));
      made.forEach((it, j) => Object.assign(it.rec.place, {x: j - (made.length - 1) / 2, y: -1.2 - back, turn: 0}));
    })) return;
    S.sel = []; render(); fit();
  }
  // (0.44) furniture from the game's Downloads folder with seat or bed spots, asked for once a visit
  function ccPieces() {
    if (S.ccPieces === undefined) {
      S.ccPieces = null;
      api("/api/studio/ccfurniture.json").then(r => { S.ccPieces = r?.error ? undefined : r?.pieces || []; if (S.open && r?.pieces?.length && $("#scAddList")?.isConnected) addBoxCC?.(); }).catch(() => { S.ccPieces = undefined; });
    }
    return S.ccPieces || [];
  }
  async function addCC(id) {
    const p = (S.ccPieces || []).find(x => x.id === id);
    if (!p) return;
    if (!await change(["items"], async () => { await newItem(p.key, p.id); })) return;
    S.sel = []; render(); fit();
  }
  async function addDiningSet() {
    if (!await change(["items"], async () => {
      const t = await newItem("diningtable");
      if (!t) return;
      const b = pieceBox(t.stage), cx = t.rec.place.x + (b.x0 + b.x1) / 2, cy = t.rec.place.y + (b.y0 + b.y1) / 2;
      const hx = (b.x1 - b.x0) / 2 + 0.35, hy = (b.y1 - b.y0) / 2 + 0.35;
      for (const [dx, dy] of [[0, -hy], [0, hy], [-hx, 0], [hx, 0]]) {
        const c = await newItem("diningchair");
        if (!c) break;
        // (a chair's front is +y: each one turned to face the middle of the table)
        const turn = Math.atan2(-dx, dy) + Math.PI, cb = pieceBox(c.stage), mx = (cb.x0 + cb.x1) / 2, my = (cb.y0 + cb.y1) / 2;
        const co = Math.cos(turn), sn = Math.sin(turn);
        Object.assign(c.rec.place, {x: cx + dx - (co * mx - sn * my), y: cy + dy - (sn * mx + co * my), turn});
      }
    })) return;
    S.sel = []; render();
  }
  // the room: a floor and walls in two of the game's coverings; or a lot of the neighbourhood (step 13b), its model
  // around the scene, the chosen spot in the middle
  const LOT_LIT = ["sunset", "night"];   // (1.05: the scene lights in which a lot's lamps are on, in their own lit materials)
  const lotQuery = l => `${l.things ? "&things=1" : ""}${l.at ? `&at=${l.at.map(c => +c.toFixed(3)).join(",")}` : ""}${l.level ? `&level=${l.level}` : ""}${l.gone?.length ? `&gone=${l.gone.join(",")}` : ""}${l.things && litNow() ? "&lit=1" : ""}`;
  const litNow = () => LOT_LIT.includes(S.scene.light) || (S.scene.light === "game" && GS.to === "night");   // (phase 3.3: lamps on at the game's night)
  const roomId = () => S.scene.lot ? `lot|${S.scene.hood}|${S.scene.lot.id}|${S.scene.lot.where || "front"}${lotQuery(S.scene.lot)}` : S.scene.room ? S.scene.room.floor + "|" + S.scene.room.wall : "";
  // (fetched each time it's asked for, not kept: quick, and a lot saved again in the game shows as it is now)
  async function loadLot(fromDialog = false) {
    const want = S.scene.lot, id = roomId();
    if (S.room?.id === id) { S.room.rec.place.turn = want.turn || 0; return; }   // (only turned: the view keeps this place)
    try {
      const near = S.lotNear; S.lotNear = false;   // (13d: a floor chosen from where it has none: its nearest spot)
      const r = await api(`/api/studio/lot.json?hood=${encodeURIComponent(S.scene.hood)}&id=${want.id}&where=${want.where || "front"}${lotQuery(want)}${near ? "&near=1" : ""}`);
      if (r?.error || !r?.body) throw new Error(r?.error || "the tracker didn't answer");
      S.room = {id, key: "room", rec: {place: {x: 0, y: 0, turn: want.turn || 0}}, stage: r, slot: undefined};
      if (near && r.lot?.spot && S.scene.lot === want) { S.scene.lot = {...want, at: r.lot.spot}; S.room.id = roomId(); }
    } catch (e) {
      S.room = null;
      if (fromDialog && S.scene.lot === want) S.scene.lot = null;   // (one chosen that can't be drawn isn't kept; a saved scene keeps its lot)
      const w = why(e);
      S.err = `Couldn't put the scene on that lot: ${w}.${/saved/.test(w) ? " Save the lot in the game, then try again." : " Try again."}`;
    }
  }
  // ---- (1.05, C) life on a lot: ceiling fans and windmills turn with the game's own clips, and a door opens as a Sim
  // stands in it, away from them (the game's two door clips, one each way), then shuts again when they've gone (the
  // lot's "moves": bones the lot's moving parts are bound to, posed here 30 times a second); and with "flicker", its
  // moving textures (candle flames, screens: the view moves them as it draws) drawn again 15 times a second
  const LOT_DOOR_NEAR = 0.8;   // (m from where a Sim stands in a doorway: ours, about a step either side of it)
  const lotLife = {raf: 0, t0: 0, last: 0, flick: 0, doors: new Map(), clips: new WeakMap(), view: null, room: null};
  const lotClip = c => { let d = lotLife.clips.get(c); if (!d) { d = new Float32Array(Uint8Array.from(atob(c.data), ch => ch.charCodeAt(0)).buffer); lotLife.clips.set(c, d); } return d; };
  function lotLifeTick(now) {
    lotLife.raf = 0;
    const moves = S.room?.stage?.moves || [], flicker = !!S.room?.stage?.flicker && quality() !== "light";   // (Light quality: flames keep still)
    if (!S.open || !S.view || (!moves.length && !flicker) || S.room.slot === undefined) return;
    lotLife.raf = requestAnimationFrame(lotLifeTick);
    if (document.hidden || now - lotLife.last < 1000 / 30) return;
    const dt = lotLife.last ? Math.min(0.2, (now - lotLife.last) / 1000) : 0;
    lotLife.last = now;
    let changed = lotLife.view !== S.view || lotLife.room !== S.room;
    if (lotLife.room !== S.room) lotLife.doors.clear();
    lotLife.view = S.view; lotLife.room = S.room;
    const tn = -(S.room.rec.place.turn || 0), c = Math.cos(tn), sn = Math.sin(tn);   // (the Sims' places in the lot's own turn)
    const sims = shown().map(a => a.rec.place).filter(Boolean).map(p => [c * (p.x || 0) - sn * (p.y || 0), sn * (p.x || 0) + c * (p.y || 0)]);
    const bones = [];
    for (const m of moves) {
      let clip = m.clips[0], f;
      if (m.kind === "door") {
        const d = lotLife.doors.get(m.n) || {p: 0, k: 0};
        const near = Math.abs(m.at[2]) < 1.2 ? sims.find(([x, y]) => Math.hypot(x - m.at[0], y - m.at[1]) < LOT_DOOR_NEAR) : null;   // (on the floor shown)
        if (near && d.p === 0) {   // (swung away from the Sim: the clip that opens to the other side)
          const side = (near[0] - m.at[0]) * m.north[0] + (near[1] - m.at[1]) * m.north[1] >= 0 ? 1 : -1;
          d.k = Math.max(0, m.swing.indexOf(-side));
        }
        const p = Math.max(0, Math.min(1, d.p + (near ? 1 : -1) * dt * m.fps / Math.max(1, m.clips[d.k].frames - 1)));
        if (p !== d.p) changed = true;
        d.p = p; lotLife.doors.set(m.n, d);
        clip = m.clips[d.k]; f = Math.round(p * (clip.frames - 1));
      } else { f = Math.floor((now - lotLife.t0) / 1000 * m.fps) % clip.frames; changed = true; }
      const D = lotClip(clip), nb = m.bones.length;
      m.bones.forEach((b, i) => { const o = 7 * (f * nb + i); bones[b] = {q: [D[o], D[o + 1], D[o + 2], D[o + 3]], t: [D[o + 4], D[o + 5], D[o + 6]]}; });
    }
    if (flicker && now - lotLife.flick >= 1000 / 15) { lotLife.flick = now; changed = true; }
    if (!changed) return;
    if (moves.length) S.view.poseActor(S.room.slot, bones);
    if (!S.playing && !fading) { const k = cam(); S.view.draw(k.yaw, -k.pitch * deg, k.zoom, k.lift, k.pan); }
  }
  const lotLifeStart = () => { if (!lotLife.raf && S.open && (S.room?.stage?.moves?.length || (S.room?.stage?.flicker && quality() !== "light"))) { lotLife.t0 ||= performance.now(); lotLife.raf = requestAnimationFrame(lotLifeTick); } };
  async function loadRoom(fromDialog = false) {
    if (S.scene.lot) return loadLot(fromDialog);
    const want = S.scene.room;
    if (!want) { S.room = null; return; }
    const id = want.floor + "|" + want.wall;
    if (S.room?.id === id) return;
    try {
      const r = objCache.get("room|" + id) || await api(`/api/studio/room?floor=${encodeURIComponent(want.floor)}&wall=${encodeURIComponent(want.wall)}`);
      if (r?.error || !r?.body) throw new Error(r?.error || "the tracker didn't answer");
      keepObj("room|" + id, r);
      S.room = {id, key: "room", rec: {place: {x: 0, y: 0, turn: 0}}, stage: r, slot: undefined};
    } catch (e) { S.room = null; if (S.scene.room === want) S.scene.room = null; S.err = `Couldn't make the room: ${(e.message || "").replace(/\.$/, "")}. Try again.`; }
  }
  async function roomDialog() {
    busy("Reading the game's floors and walls");
    let m = null;
    try { m = await api("/api/studio/rooms"); } catch {}
    busy("");
    if (!m || m.error) { S.err = `Couldn't list the game's floors and walls: ${((m && m.error) || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; return render(); }
    const now = S.scene.room || {floor: m.floors[0]?.[0], wall: m.walls[0]?.[0]};
    const sel = (id, list, v) => `<select id="${id}">${list.map(([k, t]) => `<option value="${esc(k)}"${k === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
    dialog("A room", field("Floor", sel("scRoomFloor", m.floors, now.floor)) + field("Walls", sel("scRoomWall", m.walls, now.wall))
      + `<p class="hint">A floor and three walls in the game's own coverings, behind and under everyone.</p>`
      + `<div class="sc-dlg-end">${S.scene.room ? `<button type="button" class="btn" id="scRoomOff">No room</button>` : ""}<button type="button" class="btn primary" id="scRoomGo">Use this room</button></div>`, box => {
      const go = async room => {
        closeDialog();
        if (room && (!room.floor || !room.wall)) return;
        await change(["bg"], async () => {
          const was = S.scene.room;
          const wasLot = S.scene.lot;
          S.scene.room = room; S.err = "";
          if (room) S.scene.lot = null;   // (a room or a lot, not both)
          await loadRoom();
          if (room && !S.room) { S.scene.room = was; S.scene.lot = wasLot; if (was || wasLot) await loadRoom(); }   // (one that couldn't be made isn't kept; the one before is drawn again)
        });
        render();
      };
      box.querySelector("#scRoomGo").onclick = () => go({floor: box.querySelector("#scRoomFloor").value, wall: box.querySelector("#scRoomWall").value});
      box.querySelector("#scRoomOff") && (box.querySelector("#scRoomOff").onclick = () => go(null));
    });
  }
  const WHERE = [["front", "In front of the buildings"], ["inside", "Among the buildings"], ["middle", "The middle of the lot"]];
  const TURNS = [[0, "As built"], [Math.PI / 2, "A quarter turn left"], [Math.PI, "A half turn"], [-Math.PI / 2, "A quarter turn right"]];
  async function lotSceneDialog() {
    let got = null;
    try { got = await api(`/api/studio/lots.json?hood=${encodeURIComponent(S.scene.hood)}`); } catch {}
    if (!got?.lots) { S.err = `Couldn't list the neighbourhood's lots: ${why({message: got?.error})}. Try again.`; return render(); }
    const now = S.scene.lot || {id: got.lots[0]?.id, where: "front", turn: 0, things: true};
    if (S.lotList?.hood === S.scene.hood) S.lotList.lots = got.lots;
    dialog("A lot", got.lots.length ? field("Lot", `<select id="scLotId">${got.lots.map(l => `<option value="${l.id}"${l.id === now.id ? " selected" : ""}>${esc(l.name)} · ${esc(l.kind)}${l.size ? " · " + esc(l.size) : ""}</option>`).join("")}</select>`)
        + field("Where the scene is", `<select id="scLotWhere">${WHERE.map(([k, t]) => `<option value="${k}"${k === (now.where || "front") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
        + field("Turn the lot", `<select id="scLotTurn">${TURNS.map(([k, t]) => `<option value="${k}"${Math.abs(k - (now.turn || 0)) < 1e-6 ? " selected" : ""}>${t}</option>`).join("")}</select>`)
        + `<label class="sc-check"><input type="checkbox" id="scLotThings"${now.things ? " checked" : ""}> Things on the lot</label>`
        + `<p class="hint">The lot from its saved file: ground, walls and roofs as the neighbourhood view shows them, and the game's own furniture and objects where they stand.</p>`
        + `<div class="sc-dlg-end">${S.scene.lot ? `<button type="button" class="btn" id="scLotOff">No lot</button>` : ""}<button type="button" class="btn primary" id="scLotGo">Use this lot</button></div>`
      : `<p class="hint">This neighbourhood has no lot files yet.</p>`, box => {
      const go = lot => { closeDialog(); return useLot(lot); };
      box.querySelector("#scLotGo")?.addEventListener("click", () => {
        const id = +box.querySelector("#scLotId").value, l = got.lots.find(x => x.id === id), was = S.scene.lot;
        const kept = was?.id === id ? Object.fromEntries(["level", "walls", "top", "gone"].filter(k => was[k]).map(k => [k, was[k]])) : {};   // (13d: the same lot again keeps its floor, walls and things taken off)
        go({id, name: (l?.name || "").slice(0, 120), where: box.querySelector("#scLotWhere").value, turn: +box.querySelector("#scLotTurn").value, things: box.querySelector("#scLotThings").checked, ...kept});
      });
      box.querySelector("#scLotOff")?.addEventListener("click", () => go(null));
    });
  }
  async function addItem(key) {
    let it = null;
    if (!await change(["items"], async () => { it = await newItem(key); })) return;
    if (it) S.sel = ["i" + (S.scene.items.length - 1)];
    render();
  }
  // pieces taken out of the list, the seats on the ones after them renumbered (a part of "sims", for Undo)
  function dropItems(drop) {
    const keep = S.scene.items.map((r, k) => !drop(r, k)), moved = [];
    let n = 0; keep.forEach(k => moved.push(k ? n++ : -1));
    S.scene.items = S.scene.items.filter((_, k) => keep[k]); S.items = S.items.filter((_, k) => keep[k]);
    S.scene.sims.forEach(r => { if (r.seat) r.seat = moved[r.seat.item] >= 0 ? {...r.seat, item: moved[r.seat.item]} : null; });
  }
  // the background: a gradient, a picture, or the photo booth backdrop's colour
  async function setBackdrop(v) {
    if (S.scene.backdrop === v) return;
    if (isPicture(v)) loadPicture(v);
    await change(["bg"], () => { S.scene.backdrop = v; });
    render();
  }
  const blobB64 = blob => new Promise((ok, no) => { const fr = new FileReader(); fr.onload = () => ok(String(fr.result).split(",")[1]); fr.onerror = () => no(new Error("the file couldn't be read")); fr.readAsDataURL(blob); });
  // the player's own picture: read here (never run), drawn again at most 2048 pixels as a JPEG, kept by the tracker
  async function ownPicture(f) {
    if (f.size > 25e6) return toast("Couldn't use that picture: it's bigger than 25 MB. Try a smaller one.", true);
    let img;
    try { img = await createImageBitmap(f); } catch { return toast("Couldn't use that picture: it isn't a picture this window can read. Try a JPEG or PNG file.", true); }
    busy("Keeping the picture");
    try {
      const k = Math.min(1, 2048 / Math.max(img.width, img.height)), c = document.createElement("canvas");
      c.width = Math.max(1, Math.round(img.width * k)); c.height = Math.max(1, Math.round(img.height * k));
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      img.close();
      const blob = await new Promise(r => c.toBlob(r, "image/jpeg", 0.88));
      const r = await api("/api/studio/picture", {data: await blobB64(blob)});
      busy("");
      await setBackdrop("pic:" + r.id);
    } catch (e) { busy(""); toast(`Couldn't keep that picture: ${(e.message || "").replace(/\.$/, "")}. Try again.`, true); }
  }
  function lotDialog() {
    const lots = (data.lots || []).filter(l => l.name).sort((a, b) => a.name.localeCompare(b.name));
    dialog("A lot's picture", lots.length ? `<p class="hint">The picture the game keeps of each lot, as on the map.</p><ul class="sc-list sc-lots">` + lots.map(l =>
        `<li class="sc-row"><img src="/api/hood/${encodeURIComponent(S.scene.hood)}/lot/${l.id}.jpg" alt="" loading="lazy" width="64" height="48"><div><b>${esc(l.name)}</b><small>${esc(l.kind || "")}</small></div>`
        + `<button type="button" class="btn small primary" data-sc-lot="${l.id}">Use</button></li>`).join("") + `</ul>`
      : `<p class="hint">This neighbourhood has no lots the tracker has read yet.</p>`, box => {
      box.querySelectorAll("[data-sc-lot]").forEach(b => b.onclick = () => { closeDialog(); setBackdrop("lot:" + b.dataset.scLot); });
    });
  }
  // ---- (13d-13g) walking round a lot: walls up, cut away or down; the floor stood on and the floors shown; the
  // spot moved by a double-click on the ground; things on the lot clicked to make them scene pieces or take them
  // away; and the Sims who live there brought in
  const FLOOR_NAMES = ["The ground outside", "Ground floor", "First floor", "Second floor", "Third floor", "Fourth floor", "Fifth floor", "Sixth floor"];
  // each floor's name: where the lot has a house on a foundation (info.found), the ground is outside
  const floorNames = (f, found) => f.map((_, k) => FLOOR_NAMES[found ? k : k + 1] || `Floor ${k}`);
  const lotInfo = () => S.scene.lot && S.room?.stage?.lot || null;
  const lotThing = n => n == null ? null : (S.room?.stage?.things || []).find(t => t[0] === n) || null;
  // the highest height drawn (m above the scene's floor), or null for every floor
  // the height everything above is hidden from: under the floor above the one chosen in "Show up to", or (walls cut
  // away or down, as the game's cutaway) the floor stood on; null for none
  const lotTop = () => {
    const info = lotInfo(), f = info?.floors || [], L = S.scene.lot?.top || (S.scene.lot?.walls ? info?.level || 1 : 0);
    const k = f.findIndex(x => x[0] === L);
    return k >= 0 && k + 1 < f.length ? f[k + 1][1] - 0.05 : null;
  };
  const lotView = () => lotInfo() ? {walls: S.scene.lot.walls || "", top: S.scene.lot.top || S.scene.lot.walls ? lotTop() ?? 1e9 : null} : null;
  function lotHtml() {
    const l = S.scene.lot, info = lotInfo();
    if (!l || !info) return "";
    const floors = info.floors || [], taken = new Set(S.scene.items.map(it => LOT_MODEL.exec(it.model || "")).filter(m => m && +m[1] === l.id).map(m => +m[2]));
    const away = (l.gone || []).filter(n => !taken.has(n)).length;
    const sel = (id, list, v) => `<select id="${id}">${list.map(([k, t]) => `<option value="${k}"${String(k) === String(v) ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
    const names = floorNames(floors, !!info.found), dis = S.playing ? " disabled" : "";
    // (Part 7) where on the lot, its turn and the things on it, changed here after choosing it in Setting
    return fold("lot", "The lot", field("Where", `<select id="scLotAt"${dis}>${WHERE.map(([k, t]) => `<option value="${k}"${k === (l.where || "front") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + field("Turn", `<select id="scLotSpin"${dis}>${TURNS.map(([k, t]) => `<option value="${k}"${Math.abs(k - (l.turn || 0)) < 1e-6 ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<label class="sc-check"><input type="checkbox" id="scLotStuff"${l.things ? " checked" : ""}${dis}> Things on the lot</label>`
      + field("Walls", sel("scLotWalls", [["", "Up"], ["cut", "Cut away"], ["down", "Down"]], l.walls || ""))
      + (floors.length > 1 ? field("Stand on", sel("scLotLevel", floors.map(([L], k) => [L, names[k]]), info.level || 1))
        + field("Show up to", sel("scLotTop", [[0, l.walls ? "The floor stood on" : "The roof"], ...floors.map(([L], k) => [L, names[k]])], l.top || 0)) : "")
      + `<div class="sc-tools"><button type="button" class="btn small" id="scLotHome" title="Add the household who lives here, and anyone the Live link sees"${S.playing ? " disabled" : ""}>Add who lives here</button>`
      + (away ? `<button type="button" class="btn small" id="scLotBack" title="Put back the things taken away">Put back (${away})</button>` : "") + `</div>`
      + `<p class="hint">Double-click the ground to move the scene there${l.things ? "; click a thing on the lot to move it or take it away" : ""}.</p>`);
  }
  // where on the scene's floor (z 0) a point of the picture is, or null where it looks above the horizon
  function floorAt(px, py) {
    const cv = $("#scCv"), k = S.view?.camera;
    if (!cv || !k) return null;
    const U = S.view.unproject(px - cv.clientWidth / 2, py - cv.clientHeight / 2, 1, -1);
    const ct = Math.cos(k.tilt), st = Math.sin(k.tilt), F = [ct * Math.sin(k.yaw), ct * Math.cos(k.yaw), -st], T = [k.cx + k.px, k.py, k.cz];
    const den = U[2] - F[2], d = den ? -(T[2] + k.dist * F[2]) / den : -1;
    if (!(d > 0) || d > 400) return null;
    return [0, 1, 2].map(c => T[c] + d * U[c] + (k.dist - d) * F[c]);
  }
  // (1.05) the lot's ground and floor tiles as drawn, each [is a floor tile, its triangles' corners], read once a lot
  const LOT_TRIS = new WeakMap();
  const lotTris = st => {
    if (LOT_TRIS.has(st)) return LOT_TRIS.get(st);
    const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer, out = [];
    for (const pt of st.body?.parts || []) {
      const m = pt.mesh;
      if (!m?.pos || !m.tri || !(m.ground || m.floor)) continue;
      const p = new Float32Array(bytes(m.pos)), t = m.tri32 ? new Uint32Array(bytes(m.tri)) : new Uint16Array(bytes(m.tri)), v = new Float32Array(3 * t.length);
      for (let i = 0; i < t.length; i++) for (let c = 0; c < 3; c++) v[3 * i + c] = p[3 * t[i] + c];
      out.push([!!m.floor, v]);
    }
    LOT_TRIS.set(st, out);
    return out;
  };
  // (1.05) the lot's ground or floor under a point of the picture, as drawn (a slope, a foundation, another storey):
  // {at: [x, y, z] in the scene, level: the floor it's on}, or the scene's own floor (z 0) where the lot has none
  function lotFloorAt(px, py) {
    const flat = floorAt(px, py), cv = $("#scCv"), k = S.view?.camera, info = lotInfo(), pl = S.room && S.view?.places?.[S.room.slot];
    const level = info?.level || 1;
    if (!cv || !k || !pl || !S.room.stage) return flat && {at: flat, level};
    const U = S.view.unproject(px - cv.clientWidth / 2, py - cv.clientHeight / 2, 1, -1);
    const ct = Math.cos(k.tilt), st = Math.sin(k.tilt), F = [ct * Math.sin(k.yaw), ct * Math.cos(k.yaw), -st];
    const O = [k.cx + k.px + k.dist * F[0], k.py + k.dist * F[1], k.cz + k.dist * F[2]], D = [U[0] - F[0], U[1] - F[1], U[2] - F[2]];
    // (into the lot's own space: the scene's turned and carried back)
    const c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0), back = v => [c * v[0] + sn * v[1], -sn * v[0] + c * v[1], v[2]];
    const o = back([O[0] - (pl.x || 0), O[1] - (pl.y || 0), O[2]]), dr = back(D), top = lotView()?.top ?? 1e9;
    let best = null;
    for (const [isFloor, v] of lotTris(S.room.stage)) {
      for (let i = 0; i < v.length; i += 9) {
        if (v[i + 2] > top || v[i + 5] > top || v[i + 8] > top) continue;   // (hidden above the floor shown)
        const e1 = [v[i + 3] - v[i], v[i + 4] - v[i + 1], v[i + 5] - v[i + 2]], e2 = [v[i + 6] - v[i], v[i + 7] - v[i + 1], v[i + 8] - v[i + 2]];
        const h = [dr[1] * e2[2] - dr[2] * e2[1], dr[2] * e2[0] - dr[0] * e2[2], dr[0] * e2[1] - dr[1] * e2[0]];
        const a = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2];
        if (Math.abs(a) < 1e-12) continue;
        const s = [o[0] - v[i], o[1] - v[i + 1], o[2] - v[i + 2]], u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / a;
        if (u < 0 || u > 1) continue;
        const q = [s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]];
        const w = (dr[0] * q[0] + dr[1] * q[1] + dr[2] * q[2]) / a;
        if (w < 0 || u + w > 1) continue;
        const d = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / a;
        if (d > 0 && (!best || d < best.d)) best = {d, isFloor};
      }
    }
    if (!best) return flat && {at: flat, level};
    const at = [0, 1, 2].map(i => O[i] + best.d * D[i]);
    // (the floor it's on: the ground, or the storey whose height here is nearest the tile's)
    let L = 1;
    if (best.isFloor) {
      const fl = info?.floors || [[1, 0]];
      L = fl.reduce((b, f) => Math.abs(f[1] - at[2]) < Math.abs(b[1] - at[2]) ? f : b, fl[0])[0];
    }
    return {at, level: L};
  }
  // the lot moved under the scene (another spot or floor): the pieces taken off it, and anyone sitting or lying on
  // them, move with it so they stay where they were in the house (others stay with the camera)
  function lotCarry(was, now) {
    if (!was?.spot || !now?.spot || !S.scene.lot) return;
    const t = S.scene.lot.turn || 0, c = Math.cos(t), sn = Math.sin(t);
    const ex = now.spot[0] - was.spot[0], ey = now.spot[1] - was.spot[1], dx = c * ex - sn * ey, dy = sn * ex + c * ey;
    const f0 = (was.floors || []).find(f => f[0] === 1), f1 = (now.floors || []).find(f => f[0] === 1), dz = f0 && f1 ? f1[1] - f0[1] : 0;
    if (Math.abs(dx) < 1e-6 && Math.abs(dy) < 1e-6 && Math.abs(dz) < 1e-6) return;
    S.scene.items.forEach((it, k) => {
      const m = LOT_MODEL.exec(it.model || "");
      if (!m || +m[1] !== S.scene.lot.id) return;
      Object.assign(it.place, {x: it.place.x + dx, y: it.place.y + dy});
      const z = Math.max(-999999, Math.min(999999, (m[3] === "m" ? -1 : 1) * +m[4] + Math.round(dz * 1000)));
      it.model = `lot_${m[1]}_${m[2]}_${z < 0 ? "m" : "p"}${Math.abs(z)}`;
      if (S.items[k]) { S.items[k].stage = null; S.items[k].err = ""; }
      S.scene.sims.forEach(r => { if (r.seat?.item === k) Object.assign(r.place, {x: r.place.x + dx, y: r.place.y + dy}); });
    });
  }
  async function lotMove(want, words, near = false) {   // the scene's lot with a new spot or floor, and what was taken off it along
    const was = lotInfo();
    busy(words);
    S.lotNear = near;
    try { await change(["bg", "sims"], async () => { S.scene.lot = {...S.scene.lot, ...want}; await loadRoom(); lotCarry(was, lotInfo()); }); } finally { busy(""); }
    await refresh();
  }
  async function moveSpot(w, level) {   // the scene's middle moved to that point of the lot (everyone comes along)
    const l = S.scene.lot, info = lotInfo();
    if (!l || !info?.spot) return;
    const t = l.turn || 0, lx = Math.cos(t) * w[0] + Math.sin(t) * w[1], ly = -Math.sin(t) * w[0] + Math.cos(t) * w[1];
    // (1.05) onto the floor the pointer was on: another storey, or the ground off a house's foundation
    const on = level && level !== (info.level || 1) ? {level} : {};
    await lotMove({at: [info.spot[0] - lx, info.spot[1] - ly], ...on}, on.level ? "Going to that floor" : "Walking round the lot");
  }
  function lotThingAt(px, py) {
    if (!S.view || S.room?.slot === undefined) return null;
    let best = null, bd = 28;
    const top = lotView()?.top ?? 1e9;
    for (const t of S.room.stage?.things || []) {
      if (t[6] > top) continue;
      const q = S.view.project([t[4], t[5], t[6] + 0.3], S.room.slot);
      if (q) { const d = Math.hypot(q.x - px, q.y - py); if (d < bd) { bd = d; best = t[0]; } }
    }
    return best;
  }
  function lotMark() {   // a ring round the thing on the lot that's selected
    const el = $("#scLotMark"), t = lotThing(S.lotSel), q = t && S.view && S.room?.slot !== undefined ? S.view.project([t[4], t[5], t[6] + 0.3], S.room.slot) : null;
    if (!el) return;
    el.hidden = !q;
    if (q) Object.assign(el.style, {left: q.x + "px", top: q.y + "px"});
  }
  async function lotTake(n) {
    const t = lotThing(n), l = S.scene.lot;
    if (!t || !l) return;
    const c = Math.cos(l.turn || 0), s = Math.sin(l.turn || 0), dz = Math.round(t[6] * 1000);
    let it = null;
    if (!await change(["items", "bg"], async () => {
      it = await newItem(t[2] || "thing", `lot_${l.id}_${n}_${dz < 0 ? "m" : "p"}${Math.min(999999, Math.abs(dz))}`);
      if (!it) return;
      Object.assign(it.rec.place, {x: c * t[4] - s * t[5], y: s * t[4] + c * t[5], turn: t[7] + (l.turn || 0)});
      S.scene.lot = {...l, gone: [...new Set([...(l.gone || []), n])]};
    })) return;
    S.lotSel = null;
    if (it) S.sel = ["i" + (S.scene.items.length - 1)];
    await refresh();
  }
  async function lotDrop(n) {
    const l = S.scene.lot;
    if (!l || !lotThing(n)) return;
    S.lotSel = null;
    await change(["bg"], () => { S.scene.lot = {...l, gone: [...new Set([...(l.gone || []), n])]}; });
    await refresh();
  }
  async function lotBack() {   // what was taken away put back; things made into scene pieces stay pieces
    const l = S.scene.lot;
    if (!l) return;
    const taken = new Set(S.scene.items.map(it => LOT_MODEL.exec(it.model || "")).filter(m => m && +m[1] === l.id).map(m => +m[2]));
    await change(["bg"], () => { S.scene.lot = {...l, gone: (l.gone || []).filter(n => taken.has(n))}; });
    await refresh();
  }
  async function lotHome() {   // (13g) the household living on the lot, and the Sims the Live link sees there now
    const l = S.scene.lot;
    if (!l) return;
    let d = null;
    try { d = await hoodData(S.scene.hood); } catch {}
    const fams = (d?.families || []).filter(f => f.household && f.lot === l.id);
    const byGuid = new Map((d?.sims || []).map(x => [x.guid, x]));
    const guids = fams.flatMap(f => f.members).filter(g => sceneAble(byGuid.get(g)) && !byGuid.get(g).dead);
    try {
      const live = (await api("/api/live"))?.live;
      const home = live?.hood === S.scene.hood && (d?.families || []).find(f => f.id === live.household?.id);
      if (home?.lot === l.id) for (const g of Object.keys(live.sims || {})) if (sceneAble(byGuid.get(g))) guids.push(g);   // (visitors too: saves don't keep them)
    } catch {}
    const all = [...new Set(guids)];
    if (!all.length) return toast("No one lives on this lot.");
    await addSims(all, S.scene.hood);
  }

  // ---- framing guides (G9): the frame Photo keeps, with the rest dimmed, and a rule-of-thirds grid
  const GUIDES = [["", "None"], ["square", "Square"], ["4:5", "4:5 (portrait)"], ["16:9", "16:9 (wide)"], ["9:16", "9:16 (tall)"]];
  const guideAspect = g => ({square: 1, "4:5": 0.8, "16:9": 16 / 9, "9:16": 9 / 16})[g] || 0;
  function frameRect() {
    const st = $("#scStage"), W = st?.clientWidth || 1, H = st?.clientHeight || 1, a = guideAspect(S.scene.guide);
    if (!a) return {x: 0, y: 0, w: W, h: H};
    let w = W * 0.94, h = w / a;
    if (h > H * 0.94) { h = H * 0.94; w = h * a; }
    return {x: (W - w) / 2, y: (H - h) / 2, w, h};
  }
  function frame() {
    const el = $("#scFrame"); if (!el) return;
    const r = frameRect();
    el.hidden = !S.scene.guide && !S.scene.grid;
    el.classList.toggle("masked", !!S.scene.guide); el.classList.toggle("grid", !!S.scene.grid);
    Object.assign(el.style, {left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px"});
  }
  let extrasAsked = false;
  function loadExtras() {   // the extra pieces this game has (asked once the game's 3D files are read)
    if (S.extras || extrasAsked) return;
    extrasAsked = true;
    api("/api/studio/extras").then(r => { extrasAsked = false; if (r.extras) { S.extras = r.extras; if (S.open) { sideAndTop(); draw(); } } }).catch(() => { extrasAsked = false; });
  }
  async function removeSel() {
    const si = selSims(), ii = selItems();
    if (!si.length && !ii.length) return;
    if (!await change(["sims", "bg"], () => {
      S.scene.sims = S.scene.sims.filter((_, i) => !si.includes(i)); S.actors = S.actors.filter((_, i) => !si.includes(i));
      if (capsOf().some(c => c.who && !S.scene.sims.some(x => x.guid === c.who))) S.scene.captions = capsOf().map(c => c.who && !S.scene.sims.some(x => x.guid === c.who) ? {...c, who: ""} : c);
      dropItems((r, k) => ii.includes(k));
      S.scene.sims.forEach((r, k) => { if (r.with && !S.scene.sims.some(x => x.guid === r.with)) { r.with = ""; r.stance = ""; S.actors[k].pending = null; } });
    })) return;
    S.sel = [];
    await refresh();
  }

  // ---------------------------------------------------------------- saving and opening
  function sceneDoc() {   // the scene object as it's saved: poses written in from the skeletons
    const sc = S.scene;
    return {...sc, sims: sc.sims.map((r, i) => {
      const a = act(i), pose = a?.sk ? {q: a.sk.q.map(x => x.map(c => Math.round(c * 1e5) / 1e5)), t: a.sk.t.map(x => x.map(c => Math.round(c * 1e5) / 1e5))} : r.pose || null;
      const {oneSpot, ...kept} = r;   // (1.04: asMade's flag isn't saved; a partner that never opened would keep it, and the server refuses it)
      const spot = oneSpotOf(r);   // (1.06 review: a couple half moved is saved on the spot they shared, to be moved again when it opens)
      const place = {...r.place, ...(spot || {})};   // (Part 9: a turn past half a circle is saved as its own within one, so it never grows out of range)
      if (Number.isFinite(place.turn) && Math.abs(place.turn) > Math.PI) place.turn = M.wrap(place.turn);
      return {...kept, ...(spot || place.turn !== r.place.turn ? {place} : {}), pose};
    }), items: sc.items.map(it => ({key: it.key, label: it.label || "", place: it.place, hidden: !!it.hidden, locked: !!it.locked, model: it.model || ""})),
      camera: {...sc.camera, pan: [...sc.camera.pan]}};
  }
  async function autosave(force) {
    if (!S.open && !force) return;
    if (S.playing?.timeline && !force) return;   // (mid-play the places move: kept once it stops)
    if (!S.scene) return;
    if (!S.scene.sims.length && !S.scene.items.length) {   // emptied on purpose: the old one mustn't come back
      if (S.lastAuto !== "empty") try { await api("/api/studio/autosave", {clear: true}); S.lastAuto = "empty"; } catch {}
      return;
    }
    const doc = sceneDoc(), sig = JSON.stringify(doc);
    if (sig === S.lastAuto) return;
    try { await api("/api/studio/autosave", {scene: doc}); S.lastAuto = sig; S.autoFail = 0; }
    catch (e) {   // (tried again in a few seconds; said once if it keeps failing, so a crash doesn't lose the scene unannounced)
      if (++S.autoFail === 3) toast(`Couldn't keep a copy of this scene: ${(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try Save.`, true);
    }
  }
  // keep (Part 9): an empty scene opened in place of the last one (another neighbourhood's, or one that couldn't be
  // read) leaves its autosave alone: only emptying a scene on purpose clears it
  async function openDoc(doc, id = "", keep = false) {
    if (held()) return false;   // (0.74: a change still being made would otherwise land in the new scene's Undo)
    if (doc.hood && doc.hood !== current) {
      const h = hoods.find(x => x.id === doc.hood);
      if (!h) { toast("Couldn't open that scene: its neighbourhood isn't here any more.", true); return false; }
      const note = toast(`Opening ${h.name}…`);
      await select(doc.hood);
      note?.remove();
      if (current !== doc.hood || !data) { toast(`Couldn't open ${h.name}: the message at the top says why. Try again.`, true); return false; }
    }
    if (!S.open || held()) return false;   // (closed, or a change started, while it was opening)
    stopPlay();
    clearTimeout(keyStepT); dragStep = null; S.capDraft = null; S.docN = (S.docN || 0) + 1;
    S.scene = {...blank(), ...doc, camera: {...blank().camera, ...doc.camera}};
    cam().cas = casOk(cam().cas);   // (B: Create-a-Sim's camera is kept with the scene it was chosen in)
    S.scene.sims = S.scene.sims.map(r => ({...r, place: {...r.place}, seat: r.seat && {...r.seat}}));
    S.scene.items = S.scene.items.map(r => ({...r, place: {...r.place}}));
    S.actors = S.scene.sims.map(newActor);
    S.items = []; syncItems();
    S.id = id; S.sel = []; S.done = []; S.undone = []; S.dirty = false; S.err = ""; S.lastAuto = keep && !S.scene.sims.length && !S.scene.items.length ? "empty" : JSON.stringify(doc); S.time = 0;
    S.viewKey = "";
    shell();
    $("#scCv")?.focus({preventScroll: true});   // (the window was rebuilt: keyboard users keep their place)
    await refresh();
    return true;
  }
  // (Part 7, problem 11) a dialog gives the focus back to the button that opened it (or the picture, if that's gone)
  let dlgFrom = null;
  const dialog = (title, body, wire) => {
    PH.dlgView?.close?.(); PH.dlgView = null;
    const box = $("#scDialog");
    const from = document.activeElement;
    if (box.hidden || !box.contains(from)) dlgFrom = from && from !== document.body && !box.contains(from) ? {el: from, id: from.id, menu: from.closest?.(".sc-menu-pop") ? S.menu : ""} : null;
    box.innerHTML = `<div class="sc-dlg" role="dialog" aria-modal="true" aria-labelledby="scDlgT"><div class="sc-dlg-head"><h3 id="scDlgT">${title}</h3>`
      + `<button type="button" class="x" data-sc-dlg-close aria-label="Close">×</button></div>${body}</div>`;
    box.hidden = false;
    box.querySelector("[data-sc-dlg-close]").onclick = closeDialog;
    wire?.(box.querySelector(".sc-dlg"));   // (0.19: the dialog's own box, so what it listens for goes with it when it closes)
    (box.querySelector("input, select, .btn.primary") || box.querySelector("button"))?.focus();
  };
  const closeDialog = () => {
    soundStop(); mvStop();
    PH.dlgView?.close?.(); PH.dlgView = null;   // (13 Dec 2026: the photo window's 3D view)
    const box = $("#scDialog"); if (box) { box.hidden = true; box.innerHTML = ""; }
    // (a button redrawn meanwhile is found again by its id; one in a menu that has closed: the menu's own button)
    const f = dlgFrom; dlgFrom = null;
    const back = f && (f.el?.isConnected && f.el.offsetParent !== null ? f.el : f.menu ? $("#" + f.menu) : f.id ? document.getElementById(f.id) : null);
    (back && back.offsetParent !== null ? back : $("#scCv"))?.focus({preventScroll: true});
  };
  function saveDialog(asNew = false) {
    if (!S.scene.sims.length && !S.scene.items.length) return toast("Add a Sim or a piece of furniture first.");
    if (asNew === true && S.id) return saveNewDialog();
    const names = S.scene.sims.map(r => r.name.split(" ")[0]).filter(Boolean);
    const guess = S.scene.name || (names.length > 2 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names.join(" and ")) || "My scene";
    dialog("Save scene", `<label class="sc-field"><span>Name</span><input type="text" id="scSaveName" maxlength="80" value="${esc(guess)}"></label>`
      + `<p class="hint">Saved scenes are kept in the tracker's data folder, never in the game.</p>`
      + `<div class="sc-dlg-end">${S.id ? `<button type="button" class="btn" id="scSaveAsNew">Save as a new scene</button>` : ""}<button type="button" class="btn primary" id="scSaveGo">${S.id ? "Save" : "Save scene"}</button></div>`, box => {
      const go = async asNew => {
        const name = box.querySelector("#scSaveName").value.trim();
        if (!name) { box.querySelector("#scSaveName").focus(); return toast("Give the scene a name.", true); }
        S.scene.name = name;
        try {
          const r = await api("/api/studio/scene", {id: asNew ? "" : S.id, scene: sceneDoc()});
          S.id = r.id; S.dirty = false; closeDialog(); toast("Saved"); sideAndTop();
        } catch (e) { toast(`Couldn't save the scene: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
      };
      box.querySelector("#scSaveGo").onclick = () => go(false);
      box.querySelector("#scSaveAsNew") && (box.querySelector("#scSaveAsNew").onclick = () => go(true));
      box.querySelector("#scSaveName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(false); } };
    });
  }
  // (Part 7) File, Save as a new scene: a copy under another name; this one stays as it was saved
  function saveNewDialog() {
    const guess = `${S.scene.name || "My scene"} (copy)`.slice(0, 80);
    dialog("Save as a new scene", `<label class="sc-field"><span>Name</span><input type="text" id="scSaveName" maxlength="80" value="${esc(guess)}"></label>`
      + `<p class="hint">The scene saved before stays as it was.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scSaveGo">Save as a new scene</button></div>`, box => {
      const go = async () => {
        const name = box.querySelector("#scSaveName").value.trim();
        if (!name) { box.querySelector("#scSaveName").focus(); return toast("Give the scene a name.", true); }
        const was = S.scene.name;
        S.scene.name = name;
        try {
          const r = await api("/api/studio/scene", {id: "", scene: sceneDoc()});
          S.id = r.id; S.dirty = false; closeDialog(); toast("Saved"); sideAndTop();
        } catch (e) { S.scene.name = was; toast(`Couldn't save the scene: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
      };
      box.querySelector("#scSaveGo").onclick = go;
      box.querySelector("#scSaveName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(); } };
    });
  }
  async function openDialog() {
    let list = [];
    try { list = (await api("/api/studio/scenes")).scenes; } catch (e) { return toast(`Couldn't list the saved scenes: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
    const hoodName = id => hoods.find(h => h.id === id)?.name || "another neighbourhood";
    const when = t => new Date(t * 1000).toLocaleString("en-GB", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
    dialog("Open a scene", (list.length ? `<ul class="sc-list">` + list.map(s => s.error
        ? `<li class="sc-row bad"><span>${esc(s.error)}</span></li>`
        : `<li class="sc-row"><div><b>${esc(s.name)}</b><small>${esc(s.who.join(", ") || "No Sims")}${s.sims > s.who.length ? ` and ${s.sims - s.who.length} more` : ""}`
          + `${s.items ? ` · ${s.items} piece${s.items === 1 ? "" : "s"} of furniture` : ""} · ${s.hood === current ? "" : esc(hoodName(s.hood)) + " · "}${esc(when(s.saved))}</small></div>`
          + `<button type="button" class="btn small primary" data-sc-open="${s.id}">Open</button>`
          + `<button type="button" class="btn small" data-sc-share="${s.id}" title="One file to send to a friend with the tracker">Share</button>`
          + `<button type="button" class="btn small sq" data-sc-del="${s.id}" aria-label="Delete ${esc(s.name)}" title="Delete this saved scene">✕</button></li>`).join("") + `</ul>`
      : `<p class="hint">No saved scenes yet: Save scene keeps the one you're working on.</p>`)
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="scOpenShared" title="A scene, photo Sim or video a friend shared">Open a shared file</button><button type="button" class="btn" id="scNew">New empty scene</button></div>`, box => {
      box.querySelectorAll("[data-sc-share]").forEach(b => b.onclick = () => window.Studio?.share("scene", [b.dataset.scShare]));   // (phase 4.3)
      box.querySelector("#scOpenShared").onclick = () => window.Studio?.openShared(() => { PH.sims = null; if (!$("#scDialog").hidden) openDialog(); });
      box.querySelectorAll("[data-sc-open]").forEach(b => b.onclick = async () => {
        try {
          const r = await api(`/api/studio/scene?id=${b.dataset.scOpen}`);
          const prev = S.scene && (S.scene.sims.length || S.scene.items.length) ? {doc: sceneDoc(), id: S.id} : null;
          closeDialog();
          if (await openDoc(r.scene, r.id) && prev && prev.id !== r.id) toast(`Opened ${r.scene.name}.`, false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
        } catch (e) { toast(`Couldn't open the scene: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
      });
      box.querySelectorAll("[data-sc-del]").forEach(b => b.onclick = async () => {
        const id = b.dataset.scDel;
        try {
          await api("/api/studio/scene/delete", {id});
          const wasOpen = S.id === id;
          if (wasOpen) S.id = "";
          openDialog();
          toast("Deleted", false, 0, {action: {label: "Undo", run: () => api("/api/studio/scene/restore", {id}).then(() => { if (wasOpen && !S.id) S.id = id; if (!$("#scDialog").hidden) openDialog(); }).catch(e => toast(`Couldn't put it back: ${e.message.replace(/\.$/, "")}. Try again.`, true))}});
        } catch (e) { toast(`Couldn't delete the scene: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
      });
      box.querySelector("#scNew").onclick = () => {
        const prev = S.scene.sims.length || S.scene.items.length ? {doc: sceneDoc(), id: S.id} : null;
        closeDialog(); openDoc(blank());
        if (prev) toast("Started a new scene.", false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
      };
    });
  }
  // the picture, at least 1080 pixels tall, drawn again off-screen with the same camera (no handles)
  // (G7) a copy kept in the tracker's data folder, shown on each pictured Sim's page; never written to the game
  async function keepPicture(out, have) {
    const people = have.filter(a => a.sim && !isKid(a) && !a.rec.photo);
    if (!people.length) return 0;
    const k = Math.min(1, 2048 / Math.max(out.width, out.height)), small = document.createElement("canvas");
    small.width = Math.round(out.width * k); small.height = Math.round(out.height * k);
    small.getContext("2d").drawImage(out, 0, 0, small.width, small.height);
    const jpeg = await new Promise(r => small.toBlob(r, "image/jpeg", 0.88));
    const data64 = await blobB64(jpeg);   // (kept with each Sim's page in their own neighbourhood)
    for (const h of new Set(people.map(a => hoodOf(a.rec)))) await api("/api/studio/keep", {data: data64, guids: [...new Set(people.filter(a => hoodOf(a.rec) === h).map(a => a.sim.guid))], hood: h, ...(S.id ? {scene: S.id} : {})});   // (0.34: the saved scene it came from)
    return people.length;
  }
  // (0.25) the tracker's own free-space check (always leaving room for the game to save) before a big file goes to
  // Downloads; false (with the reason shown) when there isn't room
  async function spaceFor(mb, what) {
    try {
      const r = await api(`/api/studio/space?mb=${Math.ceil(mb)}&what=${encodeURIComponent(what)}`);
      if (r?.error) { S.err = r.error; sideAndTop(); return false; }
    } catch {}   // (the check itself failing never stops the player)
    return true;
  }
  async function photo(o = {size: "1080", fmt: "png"}) {
    const have = shown(), its = drawnItems();
    if (!S.view || (!have.length && !its.length)) return toast("Add a Sim or a piece of furniture first.");
    if ((o.size === "2160" || (o.size === "custom" && o.h > 1440)) && !await spaceFor(o.fmt === "png" ? 80 : 20, "this picture")) return;
    const cv = $("#scCv"), ids = new Set();
    const walk = o => { if (Array.isArray(o)) o.forEach(walk); else if (o && typeof o === "object") for (const [k, v] of Object.entries(o)) {
      if (k === "tex" || k === "coat") (Array.isArray(v) ? v.flat(2) : [v]).forEach(t => typeof t === "string" ? ids.add(t) : walk(t)); else if (k !== "pos" && k !== "uv" && k !== "tri") walk(v); } };
    walk([have.map(a => a.stage), its.map(it => it.stage)]);
    busy("Making the picture");
    let blob = null, keepOut = null;
    try {
      await Promise.all([...ids].map(f3dTex));
      // drawn big enough that the frame (or the whole view) is at least 1080 pixels tall, then cut to the frame
      const fr = frameRect(), tall = o.size === "window" ? fr.h * (cv.height / cv.clientHeight) : o.size === "custom" ? o.h : +o.size || 1080;
      const k = Math.min(tall / fr.h, 8192 / Math.max(cv.clientWidth, cv.clientHeight));   // (as tall as asked, within what a graphics card draws)
      const w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k), big = document.createElement("canvas");
      const c = {...S.view.camera}, vz = S.view.zoom, vl = S.view.lift, vp = [...S.view.pan];
      let done; const ready = new Promise(r => { done = r; });
      const v2 = S3View(big, [...have.map(a => a.stage), ...its.map(it => it.stage)], {backdrop: backdropOf, size: [w, h], onReady: () => done(), frame: S.view.frame, shadows: () => !S.scene.noshadows,
                        ghost: k => k < have.length ? ghostOfActor(have[k]) : null,   // (this view numbers them in order, not by the scene view's slots)
                        places: [...have.map(a => a.rec.place), ...its.map(it => it.rec.place)]});
      if (!v2) throw new Error("3D isn't available");
      heldFollow(v2, k => { const j = have[k] ? its.indexOf(have[k].held) : -1; return j >= 0 ? have.length + j : undefined; });
      try {
      await Promise.race([ready, new Promise(r => setTimeout(r, 4000))]);
      await new Promise(r => setTimeout(r, 150));
      lightUp(v2);
      have.forEach((a, k) => {
        if (a.shown) { if (a.shown.face) v2.express(a.shown.face, k); v2.poseActor(k, a.shown.bones); return; }
        if (a.sk) { const sk = a.rec.look ? looking(a) : a.sk; v2.poseActor(k, M.bonesOf(sk, M.world(sk))); }
        v2.express(faceWeights(a), k);
      });
      v2.draw(c.yaw, c.tilt, vz, vl, vp);
      const out = document.createElement("canvas");
      out.width = Math.round(fr.w * k); out.height = Math.round(fr.h * k);
      // (the effects and captions as the screen shows them, at this size)
      compose(big, out.getContext("2d"), out.width, out.height, {sx: Math.round(fr.x * k), sy: Math.round(fr.y * k), sw: out.width, sh: out.height, frame: fr});
      blob = await new Promise(r => out.toBlob(r, o.fmt === "jpg" ? "image/jpeg" : "image/png", 0.92));
      if (o.keep) keepOut = out;
      } finally { v2.close(); }
      if (!blob) throw new Error("the picture came out empty");
      if (o.story) {   // (0.36: a shot for the story page, kept while Scene is open, not downloaded)
        // (a data URL: the page's rules show pictures from the tracker or data: only, not blob:)
        const url = await new Promise((ok, no) => { const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = () => no(new Error("the shot couldn't be kept")); f.readAsDataURL(blob); });
        STORY.shots.push({url, caption: ""});
        busy("");
        toast(`Added to the story page (${STORY.shots.length} of ${STORY_MAX}).`, false, 0, {action: {label: "Open the story page", run: storyDialog}});
        return;
      }
      const l = document.createElement("a");
      l.href = URL.createObjectURL(blob);
      l.download = `${S.scene.name || sceneTitle()}.${o.fmt === "jpg" ? "jpg" : "png"}`.replace(/[^\p{L}\p{N} .'-]/gu, "");
      document.body.appendChild(l); l.click(); l.remove();
      setTimeout(() => URL.revokeObjectURL(l.href), 4000);
      toast("Saved to your Downloads folder");
    } catch (e) { toast(`Couldn't save the picture: ${(e.message || "").replace(/\.$/, "")}. Try again.`, true); }
    busy("");
    if (keepOut) {
      try { toast(await keepPicture(keepOut, have) ? "Saved to your Downloads folder, and kept on their pages" : "Saved to your Downloads folder"); }
      catch (e) { toast(`Couldn't keep the picture on their pages: ${lc(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
    }
  }

  // ---------------------------------------------------------------- pictures and videos (step 8)
  // Camera effects (G14): the game's cinematic camera has bloom, vignette, film grain and letterbox settings on its
  // post-processing material ("cameraBloom", "cameraVignette", "camerafilmgrain", "cameraletterbox", read at
  // Code.c:2504062), keyed differently in each cinematic's own camera animation ("cinecam", Sims00.package), so the
  // amounts here are ours. Plus colour looks (ours). The same picture is made
  // live over the 3D view, for Photo and for videos, with the captions on top.
  const LOOKS = [["", "As it is"], ["warm", "Warm"], ["cool", "Cool"], ["bw", "Black and white"], ["old", "Old photo"]];
  const LOOK_FILTER = {warm: "sepia(0.22) saturate(1.18) hue-rotate(-8deg)", cool: "saturate(0.92) hue-rotate(12deg) brightness(1.02)",
                       bw: "grayscale(1) contrast(1.08)", old: "sepia(0.75) contrast(0.9) brightness(1.05) saturate(0.85)"};
  const fxOf = () => S.scene.fx || {};
  const fxOn = () => { const f = fxOf(); return !!(f.look || f.bloom || f.vignette || f.grain || f.letterbox || (S.scene.captions || []).length); };
  let grainPat = null;
  function compose(src, ctx, w, h, opts = {}) {
    const f = fxOf();
    ctx.save();
    ctx.filter = LOOK_FILTER[f.look] || "none";
    ctx.drawImage(src, opts.sx || 0, opts.sy || 0, opts.sw || src.width, opts.sh || src.height, 0, 0, w, h);
    ctx.filter = "none";
    if (f.bloom) {   // the light parts glowing: a soft, brightened copy laid over the top
      ctx.globalCompositeOperation = "screen"; ctx.globalAlpha = 0.32;
      ctx.filter = `blur(${Math.max(2, Math.round(w * 0.012))}px) brightness(1.15) ${LOOK_FILTER[f.look] || ""}`;
      ctx.drawImage(src, opts.sx || 0, opts.sy || 0, opts.sw || src.width, opts.sh || src.height, 0, 0, w, h);
      ctx.filter = "none"; ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
    }
    // (live with a frame guide on: the vignette and letterbox inside the frame, where Photo puts them)
    const R = opts.live && S.scene.guide ? (fr => ({x: fr.x * opts.scale, y: fr.y * opts.scale, w: fr.w * opts.scale, h: fr.h * opts.scale}))(frameRect()) : {x: 0, y: 0, w, h};
    if (f.vignette) {   // darker towards the corners
      const g = ctx.createRadialGradient(R.x + R.w / 2, R.y + R.h / 2, Math.min(R.w, R.h) * 0.35, R.x + R.w / 2, R.y + R.h / 2, Math.hypot(R.w, R.h) / 2);
      g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,0.55)");
      ctx.fillStyle = g; ctx.fillRect(R.x, R.y, R.w, R.h);
    }
    if (f.grain) {
      if (!grainPat) {
        const n = document.createElement("canvas"); n.width = n.height = 128;
        const nc = n.getContext("2d"), img = nc.createImageData(128, 128);
        let z = 0x2545F491; for (let i = 0; i < img.data.length; i += 4) { z ^= z << 13; z ^= z >>> 17; z ^= z << 5; const v = (z >>> 0) % 256; img.data.set([v, v, v, 40], i); }   // (seeded: a music video carried on later keeps the same grain)
        nc.putImageData(img, 0, 0); grainPat = n;
      }
      ctx.globalCompositeOperation = "overlay"; ctx.fillStyle = ctx.createPattern(grainPat, "repeat"); ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = "source-over";
    }
    if (f.letterbox) { ctx.fillStyle = "#000"; const b = Math.round(R.h * 0.1); ctx.fillRect(R.x, R.y, R.w, b); ctx.fillRect(R.x, R.y + R.h - b, R.w, b); }
    drawCaptions(ctx, w, h, opts);
    ctx.restore();
  }
  // the live picture: drawn over the 3D view whenever there's an effect or a caption
  function fxLive() {
    const fx = $("#scFx"), cv = $("#scCv");
    if (!fx || !cv) return;
    const on = fxOn() && !!S.view;
    fx.hidden = !on;
    placeCaptions();
    if (!on) return;
    if (fx.width !== cv.width || fx.height !== cv.height) { fx.width = cv.width; fx.height = cv.height; }
    fx.style.width = cv.style.width; fx.style.height = cv.style.height;
    compose(cv, fx.getContext("2d"), fx.width, fx.height, {scale: cv.width / (cv.clientWidth || cv.width), live: true});
  }

  // Captions and bubbles (G6): text on the picture, a speech or thought bubble pointing at a Sim. Each is placed by
  // the middle of its box as a share of the picture (x, y from 0 to 1), so it lands in the same place in Photo.
  const CAPTION_KINDS = [["caption", "Caption"], ["speech", "Speech bubble"], ["thought", "Thought bubble"]];
  const capsOf = () => S.scene.captions || [];
  const capText = v => String(v || "").replace(/\t/g, " ").replace(/[\x00-\x08\x0b-\x1f]/g, "").slice(0, 200);   // (a pasted tab or control character never stops a save)
  function headPx(guid) {   // where a Sim's head is on the picture, in CSS pixels, or null
    const j = S.scene.sims.findIndex(r => r.guid === guid), a = j >= 0 && act(j);
    if (!a?.sk || a.slot === undefined || !S.view) return null;
    const i = a.sk.at.head; if (i === undefined) return null;
    const t = a.shown?.sk ? M.world(a.shown.sk)[i].t : a.shown?.bones?.[a.sk.num[i]]?.t || M.world(a.sk)[i].t;   // (as it plays: the bones shown)
    const p = S.view.project([t[0], t[1], t[2] + 0.12], a.slot);
    return p && p.depth > 0.01 ? p : null;   // (Part 9: a head behind the camera has no place on the picture)
  }
  function drawCaptions(ctx, w, h, opts = {}) {
    const list = capsOf();
    if (!list.length) return;
    const cv = $("#scCv"), cw = cv?.clientWidth || w, ch = cv?.clientHeight || h;
    // (in Photo the picture is the frame cut out of the view: places are mapped into it)
    const fr = opts.frame || {x: 0, y: 0, w: cw, h: ch}, sx = w / fr.w, sy = h / fr.h;
    const font = Math.max(12, Math.round(18 * sx));
    ctx.font = `600 ${font}px "Segoe UI", system-ui, sans-serif`; ctx.textBaseline = "middle"; ctx.textAlign = "center";
    for (const c0 of list) {
      const c = S.capDraft?.id === c0.id ? {...c0, text: S.capDraft.text} : c0;
      const lines = String(c.text || "").split("\n").slice(0, 4), tw = Math.max(...lines.map(l => ctx.measureText(l).width), font * 2);
      const bw = tw + font * 1.4, bh = lines.length * font * 1.3 + font * 0.8;
      const x = (c.x * cw - fr.x) * sx, y = (c.y * ch - fr.y) * sy;
      if (c.kind === "caption") {
        ctx.fillStyle = "rgba(0,0,0,0.55)"; roundRect(ctx, x - bw / 2, y - bh / 2, bw, bh, font * 0.3); ctx.fill();
        ctx.fillStyle = "#fff";
      } else {
        // (1.05: opts.headShare, a picture drawn elsewhere (a music video): where the Sim's head is there, as shares)
        const hs = c.who && opts.headShare ? opts.headShare(c.who) : null, hp = hs ? {x: hs.x * cw, y: hs.y * ch} : c.who && !opts.headShare && headPx(c.who);
        ctx.fillStyle = "#fff"; ctx.strokeStyle = "#222"; ctx.lineWidth = Math.max(1.5, 2 * sx);
        if (hp) {   // the tail: to the Sim's head (a speech bubble), or little circles (a thought)
          const hx = (hp.x - fr.x) * sx, hy = (hp.y - fr.y) * sy, ax = x, ay = y + (hy > y ? bh / 2 : -bh / 2);
          if (c.kind === "speech") {
            const dx = hx - ax, dy = hy - ay, L = Math.hypot(dx, dy) || 1, nx = -dy / L * font * 0.45, ny = dx / L * font * 0.45;
            const ex = ax + dx * 0.75, ey = ay + dy * 0.75;
            ctx.beginPath(); ctx.moveTo(ax + nx, ay + ny); ctx.lineTo(ex, ey); ctx.lineTo(ax - nx, ay - ny); ctx.closePath(); ctx.fill(); ctx.stroke();
          } else {
            for (const [f, r] of [[0.35, 0.28], [0.6, 0.18], [0.8, 0.1]]) { ctx.beginPath(); ctx.arc(ax + (hx - ax) * f, ay + (hy - ay) * f, font * r, 0, 2 * Math.PI); ctx.fill(); ctx.stroke(); }
          }
        }
        ctx.beginPath();
        if (c.kind === "thought") ctx.ellipse(x, y, bw * 0.6, bh * 0.75, 0, 0, 2 * Math.PI); else roundRect(ctx, x - bw / 2, y - bh / 2, bw, bh, font * 0.7);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#111";
      }
      lines.forEach((l, k) => ctx.fillText(l, x, y + (k - (lines.length - 1) / 2) * font * 1.3));
    }
  }
  function roundRect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
  // invisible handles over each caption, to drag it into place
  function placeCaptions() {
    const box = $("#scCaps"), cv = $("#scCv");
    if (!box || !cv) return;
    const list = capsOf(), key = list.map(c => c.id).join(",");
    if (box.dataset.key !== key) {
      box.dataset.key = key;
      box.innerHTML = list.map(c => `<button type="button" class="sc-cap" data-sc-cap="${c.id}" title="Drag to move it" aria-label="Move the ${esc(c.kind === "caption" ? "caption" : "bubble")}"></button>`).join("");
      box.querySelectorAll("[data-sc-cap]").forEach(b => b.onpointerdown = e => {
        e.preventDefault(); e.stopPropagation(); try { b.setPointerCapture(e.pointerId); } catch {}
        if (!capsOf().some(x => x.id === b.dataset.scCap)) return;
        if (!dragStart(["bg"])) return;
        S.scene.captions = capsOf().map(x => ({...x}));   // (its own copies: history keeps the ones from before)
        const c = capsOf().find(x => x.id === b.dataset.scCap);
        const r = cv.getBoundingClientRect();
        b.onpointermove = ev => { c.x = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)); c.y = Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height)); fxLive(); };
        b.onpointerup = b.onpointercancel = () => { b.onpointermove = null; dragEnd(); };
      });
    }
    for (const b of box.children) {
      const c = list.find(x => x.id === b.dataset.scCap); if (!c) continue;
      b.style.left = (c.x * 100) + "%"; b.style.top = (c.y * 100) + "%";
    }
  }
  async function addCaption(kind) {
    if (capsOf().length >= 10) return toast("A scene can have up to 10 captions and bubbles.", true);
    const who = selSims().length === 1 ? simRec(selSims()[0]).guid : (S.scene.sims[0]?.guid || "");
    await change(["bg"], () => {
      S.scene.captions = [...capsOf(), {id: Math.random().toString(16).slice(2, 10), kind, text: kind === "caption" ? "A caption" : kind === "speech" ? "Hello" : "Hmm…",
                                        x: 0.5, y: kind === "caption" ? 0.88 : 0.18, who: kind === "caption" ? "" : who}];
    });
    sideAndTop(); draw();
  }
  const captionsHtml = () => capsOf().map((c, n) => `<div class="sc-capedit" data-sc-capid="${c.id}">`
      + field(n ? `${CAPTION_KINDS.find(k => k[0] === c.kind)?.[1] || "Caption"} ${n + 1}` : (CAPTION_KINDS.find(k => k[0] === c.kind)?.[1] || "Caption"),
              `<textarea rows="2" maxlength="200" id="scCapText-${esc(c.id)}" data-sc-captext="${c.id}" aria-label="Its words">${esc(S.capDraft?.id === c.id ? S.capDraft.text : c.text)}</textarea>`)
      + (c.kind !== "caption" ? field("Pointing at", `<select data-sc-capwho="${c.id}"><option value="">No one</option>${S.scene.sims.map((r, j) => `<option value="${esc(r.guid)}"${r.guid === c.who ? " selected" : ""}>${esc(who(j))}</option>`).join("")}</select>`) : "")
      + `<button type="button" class="btn small" data-sc-capdel="${c.id}">Remove</button></div>`).join("")
    + `<div class="sc-tools">${CAPTION_KINDS.map(([k, t]) => `<button type="button" class="btn small" data-sc-capadd="${k}">Add a ${t.toLowerCase()}</button>`).join("")}</div>`
    + `<p class="hint">Drag one on the picture to move it; Photo and videos show them as they are.</p>`;
  const effectsHtml = () => { const f = fxOf(); return field("Look", `<select id="scFxLook">${LOOKS.map(([k, t]) => `<option value="${k}"${(f.look || "") === k ? " selected" : ""}>${t}</option>`).join("")}</select>`)
    + [["bloom", "Bloom"], ["vignette", "Vignette"], ["grain", "Film grain"], ["letterbox", "Letterbox"]].map(([k, t]) => `<label class="sc-check"><input type="checkbox" data-sc-fx="${k}"${f[k] ? " checked" : ""}> ${t}</label>`).join("")
    + `<p class="hint">As the game's cinematic camera has them; the amounts are ours.</p>`; };

  // Photo (step 8): a size, PNG or JPG, and whether to keep it with the Sims in it (G7)
  const SIZES = [["window", "As the window"], ["1080", "1080p (1080 pixels tall)"], ["2160", "4K (2160 pixels tall)"], ["custom", "Another height…"]];
  // the height a size gives, shown greyed out beside it (1.04: it showed the custom 1440 whatever was chosen)
  const sizeH = (size, own) => size === "custom" ? own || 1440 : size === "window" ? (fr => Math.round(fr.h * ($("#scCv").height / ($("#scCv").clientHeight || 1))))(frameRect()) : +size || 1080;
  function pictureDialog() {   // (the picture saved from the scene; photoDialog is a Sim from a photo)
    const have = shown();
    if (!S.view || (!have.length && !drawnItems().length)) return toast("Add a Sim or a piece of furniture first.");
    const p = store.get("scPhoto", {size: "1080", fmt: "png", h: 1440});
    const keepable = have.filter(a => a.sim && !isKid(a) && !a.rec.photo);   // (photo Sims have no page in the tracker)
    // (Part 7) one box for a picture or a video: what's playing, one loop (Record one loop before), or the timeline
    const loop = !!S.playing?.loopMs && !S.playing.rec, kind = loop ? store.get("scSaveKind", "picture") : "picture";
    const vidOpts = (loop ? `<option value="loop">What's playing, one loop</option>` : "") + `<option value="timeline">The timeline, played once</option>`;
    dialog("Save picture", `<div class="sc-seg" role="group" aria-label="Save">`
        + `<button type="button" class="chip-btn${kind === "picture" ? " on" : ""}" data-sc-kind="picture" aria-pressed="${kind === "picture"}">A picture</button>`
        + `<button type="button" class="chip-btn${kind === "video" ? " on" : ""}" data-sc-kind="video" aria-pressed="${kind === "video"}">A video</button></div>`
      + `<div id="scPPic"${kind === "picture" ? "" : " hidden"}>`
      + field("Size", `<select id="scPSize">${SIZES.map(([k, t]) => `<option value="${k}"${p.size === k ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + field("Height in pixels", `<input type="number" id="scPH" min="200" max="4320" step="10" value="${sizeH(p.size, p.h)}"${p.size === "custom" ? "" : " disabled"}>`)
      + field("Format", `<select id="scPFmt"><option value="png"${p.fmt !== "jpg" ? " selected" : ""}>PNG (sharpest)</option><option value="jpg"${p.fmt === "jpg" ? " selected" : ""}>JPG (smaller file)</option></select>`)
      + (keepable.length ? `<label class="sc-check"><input type="checkbox" id="scPKeep"${p.keep ? " checked" : ""}> Keep it with ${esc(keepable.length > 2 ? "the Sims in it" : keepable.map(a => a.sim.first).join(" and "))} too</label>` : "")
      + `<p class="hint">It goes to your Downloads folder; kept pictures also show on each Sim's page, never in the game.</p>`
      + `<div class="sc-dlg-end">${STORY.shots.length ? `<button type="button" class="btn" id="scPStory">Story page (${STORY.shots.length})…</button>` : ""}`
      + `<button type="button" class="btn" id="scPAdd" title="Collect this shot for a page of several, with captions"${STORY.shots.length >= STORY_MAX ? " disabled" : ""}>Add to a story page</button>`
      + `<button type="button" class="btn" id="scPVe" title="Hold this picture still as a clip of your video">Add to my video</button>`
      + `<button type="button" class="btn primary" id="scPGo">Save picture</button></div></div>`
      + `<div id="scPVid"${kind === "video" ? "" : " hidden"}>` + field("What to record", `<select id="scPVWhat">${vidOpts}</select>`)
      + `<p class="hint">${loop ? "One run of what's playing, or the timeline from the start, as a video in your Downloads folder." : "The timeline from the start, as a video in your Downloads folder. Play a move or interaction first to record one loop of it."}</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="scPVVe" title="Draw it as a clip of a video you're putting together">Add to my video</button>`
      + `<button type="button" class="btn primary" id="scPVGo">Record the video</button></div></div>`, box => {
      box.querySelectorAll("[data-sc-kind]").forEach(b => b.onclick = () => {
        const k = b.dataset.scKind;
        box.querySelectorAll("[data-sc-kind]").forEach(x => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", String(x === b)); });
        box.querySelector("#scPPic").hidden = k !== "picture"; box.querySelector("#scPVid").hidden = k !== "video";
        store.set("scSaveKind", k);
      });
      // (1.07) a clip of the player's video, drawn frame by frame (videomake.js)
      const toVideo = kind => async () => {
        closeDialog();
        try { await veLoad(); } catch (e) { return toast(`Couldn't open the video editor: ${lc(e.message)}. Try again.`, true); }
        window.StudioVideoMake.addDialog(kind);
      };
      box.querySelector("#scPVe").onclick = toVideo("still");
      box.querySelector("#scPVVe").onclick = () => toVideo(box.querySelector("#scPVWhat").value === "loop" ? "playing" : "timeline")();
      box.querySelector("#scPVGo").onclick = async () => {
        const what = box.querySelector("#scPVWhat").value;
        closeDialog();
        if (what === "loop") return recordLoop();
        stopPlay();
        if (!S.anim) { S.anim = true; sideAndTop(); onResize(); }
        playTimeline(true);
      };
      const sz = box.querySelector("#scPSize"), hi = box.querySelector("#scPH");
      sz.onchange = () => { hi.disabled = sz.value !== "custom"; hi.value = sizeH(sz.value, store.get("scPhoto", {}).h); };
      box.querySelector("#scPAdd").onclick = () => { closeDialog(); photo({size: "1080", fmt: "jpg", story: true}); };
      box.querySelector("#scPStory") && (box.querySelector("#scPStory").onclick = storyDialog);
      box.querySelector("#scPGo").onclick = () => {
        const o = {size: sz.value, h: sz.value === "custom" ? Math.max(200, Math.min(4320, +hi.value || 1440)) : p.h || 1440, fmt: box.querySelector("#scPFmt").value, keep: !!box.querySelector("#scPKeep")?.checked};
        store.set("scPhoto", o); closeDialog(); photo(o);
      };
    });
  }

  // (0.36) Story pages (G6): up to six shots collected from Photo, laid out two across (one for a single shot) with a
  // caption under each and a title on top, saved as one picture. The shots last while Scene is open.
  const STORY = {shots: [], title: ""}, STORY_MAX = 6;
  function storyDialog() {
    if (!STORY.shots.length) return toast("Add a shot to the story page from Photo first.");
    const rows = STORY.shots.map((s, i) => `<li class="sc-row sc-storyrow"><img src="${s.url}" alt="Shot ${i + 1}" class="sc-storythumb">`
      + `<label class="sc-field"><span>Caption</span><input type="text" maxlength="120" data-sc-cap="${i}" value="${esc(s.caption)}"></label>`
      + `<div class="sc-tools"><button type="button" class="btn small" data-sc-up="${i}" title="Earlier on the page"${i ? "" : " disabled"}>Up</button>`
      + `<button type="button" class="btn small" data-sc-drop="${i}" title="Take this shot off the page">Remove</button></div></li>`).join("");
    dialog("Story page", field("Title", `<input type="text" id="scStTitle" maxlength="80" value="${esc(STORY.title)}">`) + `<ul class="sc-list">${rows}</ul>`
      + `<p class="hint">Shots are laid out two across with their captions, and saved to your Downloads folder as one picture.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scStGo">Save story page</button></div>`, box => {
      const keep = () => { STORY.title = box.querySelector("#scStTitle").value.trim(); box.querySelectorAll("[data-sc-cap]").forEach(c => { STORY.shots[+c.dataset.scCap].caption = c.value.trim(); }); };
      box.querySelectorAll("[data-sc-up]").forEach(b => b.onclick = () => { keep(); const i = +b.dataset.scUp; [STORY.shots[i - 1], STORY.shots[i]] = [STORY.shots[i], STORY.shots[i - 1]]; storyDialog(); });
      box.querySelectorAll("[data-sc-drop]").forEach(b => b.onclick = () => { keep(); STORY.shots.splice(+b.dataset.scDrop, 1); STORY.shots.length ? storyDialog() : closeDialog(); });
      box.querySelector("#scStGo").onclick = async () => { keep(); closeDialog(); await saveStory(); };
    });
  }
  async function saveStory() {
    busy("Making the story page");
    try {
      const imgs = await Promise.all(STORY.shots.map(s => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("a shot couldn't be read")); i.src = s.url; })));
      const cols = imgs.length > 1 ? 2 : 1, W = 2000, pad = 40, cw = (W - pad * (cols + 1)) / cols, font = "Segoe UI, system-ui, sans-serif";
      const titleH = STORY.title ? 110 : 0, capH = STORY.shots.some(s => s.caption) ? 80 : 0;
      const rows = [];
      for (let i = 0; i < imgs.length; i += cols) rows.push(imgs.slice(i, i + cols).map((im, j) => ({im, i: i + j, h: cw * im.height / im.width})));
      const H = Math.round(pad + titleH + rows.reduce((t, r) => t + Math.max(...r.map(c => c.h)) + capH + pad, 0));
      const cv = document.createElement("canvas"); cv.width = W; cv.height = Math.min(16000, H);
      const g = cv.getContext("2d");
      g.fillStyle = "#f6f3ee"; g.fillRect(0, 0, W, cv.height);
      g.fillStyle = "#222"; g.textAlign = "center"; g.textBaseline = "middle";
      if (STORY.title) { g.font = `600 64px ${font}`; g.fillText(STORY.title, W / 2, pad + titleH / 2 - 10, W - 2 * pad); }
      let y = pad + titleH;
      for (const r of rows) {
        const rh = Math.max(...r.map(c => c.h)), x0 = r.length < cols ? (W - cw) / 2 : pad;   // (an odd one out sits in the middle)
        r.forEach((c, j) => {
          const x = x0 + j * (cw + pad);
          g.drawImage(c.im, x, y + (rh - c.h) / 2, cw, c.h);
          const cap = STORY.shots[c.i].caption;
          if (cap) { g.font = `400 36px ${font}`; g.fillStyle = "#333"; g.fillText(cap, x + cw / 2, y + rh + capH / 2, cw); }
        });
        y += rh + capH + pad;
      }
      const blob = await new Promise(r => cv.toBlob(r, "image/png"));
      if (!blob) throw new Error("the picture came out empty");
      const l = document.createElement("a");
      l.href = URL.createObjectURL(blob);
      l.download = `${STORY.title || S.scene.name || sceneTitle()} story page.png`.replace(/[^\p{L}\p{N} .'-]/gu, "");
      document.body.appendChild(l); l.click(); l.remove();
      setTimeout(() => URL.revokeObjectURL(l.href), 4000);
      toast("Saved to your Downloads folder");
    } catch (e) { toast(`Couldn't save the story page: ${(e.message || "").replace(/\.$/, "")}. Try again.`, true); }
    busy("");
  }
  // Recording (step 8): whatever plays (an interaction, a pose or dance, the timeline), from the picture with its
  // effects and captions, for one loop of it or a set length
  function recordFrom() { return fxOn() ? $("#scFx") : $("#scCv"); }
  function startRecording(ms, onDone) {
    const src = recordFrom();
    if (typeof MediaRecorder === "undefined" || !src?.captureStream) { S.err = "Couldn't record a video: this window can't record one. Photo still works."; sideAndTop(); return null; }
    try {
      const chunks = [], rt = recType(false);
      const rec = new MediaRecorder(src.captureStream(30), {mimeType: rt.mime});
      rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      rec.onstop = () => {
        if (!chunks.length) { S.err = "Couldn't record a video: the browser stopped the recording. Try again."; sideAndTop(); onDone?.(); return; }   // (0.33)
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob(chunks, {type: rt.type}));
        a.download = `${(sceneTitle() || "Scene").replace(/[^\p{L}\p{N} .'-]/gu, "")} video.${rt.ext}`;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        toast("Saved to your Downloads folder");
        onDone?.();
      };
      rec.start();
      if (ms) setTimeout(() => { if (rec.state !== "inactive") rec.stop(); }, ms);
      return rec;
    } catch (e) { S.err = `Couldn't record a video: ${lc(e.message || "the recording didn't start").replace(/\.$/, "")}. Try again.`; sideAndTop(); return null; }
  }
  async function recordLoop() {
    const p = S.playing;
    if (!p?.loopMs || p.rec) return;
    if (!await spaceFor(100, "this video") || S.playing !== p || p.rec) return;
    p.rec = startRecording(p.loopMs, () => { if (S.playing === p) p.rec = null; sideAndTop(); });
    sideAndTop();
  }

  // Camera points on the timeline (step 8): 2 to 5 views the camera moves smoothly between while it plays
  const camKeys = () => S.scene.camkeys || [];
  function camAt(at) {
    const ks = camKeys().filter(k => k.at <= tl().len);
    if (ks.length < 2) return null;
    let k0 = ks[0], k1 = ks[ks.length - 1], w = 0;
    if (at <= k0.at) k1 = k0; else if (at >= k1.at) k0 = k1;
    else { const n = ks.findIndex(k => k.at > at); k0 = ks[n - 1]; k1 = ks[n]; w = ease((at - k0.at) / Math.max(1e-6, k1.at - k0.at)); }
    const a = k0.camera, b = k1.camera, mix = (x, y) => x + (y - x) * w;
    return {yaw: a.yaw + M.wrap(b.yaw - a.yaw) * w, pitch: mix(a.pitch, b.pitch), zoom: a.zoom * Math.pow(b.zoom / a.zoom, w), lift: mix(a.lift, b.lift), pan: [mix(a.pan[0], b.pan[0]), mix(a.pan[1], b.pan[1])]};
  }
  async function setCamKey() {
    const at = Math.round(S.time * 100) / 100, c = camUsual(), have = camKeys().filter(k => Math.abs(k.at - at) >= 0.05);
    if (have.length >= 5) return toast("The camera can have up to 5 points.", true);
    await change(["bg"], () => { S.scene.camkeys = [...have, {at, camera: {yaw: c.yaw, pitch: c.pitch, zoom: c.zoom, lift: c.lift, pan: [...c.pan]}}].sort((x, y) => x.at - y.at); });
    timeBar();
  }
  async function dropCamKey() {
    const at = S.time;
    if (!camKeys().some(k => Math.abs(k.at - at) < 0.05)) return;
    await change(["bg"], () => { S.scene.camkeys = camKeys().filter(k => Math.abs(k.at - at) >= 0.05); });
    timeBar();
  }

  // ---------------------------------------------------------------- the window
  const sceneTitle = () => {
    const n = S.scene.sims.map(r => (r.name || "").split(" ")[0]).filter(Boolean);
    return S.scene.name || (n.length ? (n.length > 2 ? `${n.slice(0, -1).join(", ")} and ${n.at(-1)}` : n.join(" and ")) : "New scene");
  };
  // (the empty scene's card hidden; the focus on its Add… goes to the picture rather than nowhere)
  function hideEmpty() {
    const e = $("#scEmpty"); if (!e || e.hidden) return;
    const had = e.contains(document.activeElement);
    e.hidden = true;
    if (had) $("#scCv")?.focus({preventScroll: true});
  }
  function busy(text, pct = null) {   // (a moving bar unless the real share done is known: no made-up percentages)
    S.busy = text;
    const box = $("#scBusy");
    if (!box) return;
    box.hidden = !text;
    if (text) { box.innerHTML = progHtml(pct, text); hideEmpty(); }
  }
  // the whole window, once; then render() and sideAndTop() fill its parts
  // ---------------------------------------------------------------- poses, dances and moves (step 7)
  // The game's own animations for the selected Sim, from Studio's catalogue for their age and sex (studio_server
  // MOVE_FAMILIES): choosing one plays it on them; "Hold this moment" keeps the pose they're in, to change by hand.
  const lc = t => String(t || "").charAt(0).toLowerCase() + String(t || "").slice(1);   // (a reason after "Couldn't X:")
  const moveFrames = new Map();   // (the last few animations played, so going back to one is instant)
  let moveReq = 0, moveTimer = 0, moveFetching = 0;
  const movesBy = new Map();
  function movesOf(a) {
    if (!a?.sim || isPet(a) || isKid(a) || !a.stage) return null;
    const k = `${hoodOf(a.rec)}|${a.sim.guid}|${a.rec.age || ""}`;
    if (!movesBy.has(k)) {
      movesBy.set(k, null);
      api(`/api/studio/moves/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json${a.rec.age ? "?age=" + encodeURIComponent(a.rec.age) : ""}`)
        .then(r => {
          if (r?.moves) movesBy.set(k, r.moves);
          else { movesBy.set(k, {error: r?.error || "the tracker didn't answer"}); setTimeout(() => movesBy.delete(k), 15000); }   // (asked again a little later)
          if (S.open) right();
        }).catch(e => { movesBy.set(k, {error: e.message || "the tracker didn't answer"}); setTimeout(() => movesBy.delete(k), 15000); if (S.open) right(); });
    }
    return movesBy.get(k);
  }
  const moveQuery = (a, extra = "") => `/api/studio/move/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json?${a.rec.age ? "age=" + encodeURIComponent(a.rec.age) + "&" : ""}${extra}`;
  const moveKey = a => `${moveQuery(a)}|${readOf(hoodOf(a.rec), a.sim)}`;   // (Part 9: what a Sim's moves are kept by)
  function playMove(si, key) {   // (moving through the list with the arrow keys asks only for the one it stops on)
    clearTimeout(moveTimer);   // (0.40: one of our dances chosen a moment ago is let go too)
    const req = ++moveReq;
    moveTimer = setTimeout(() => playMoveNow(si, key, req), 250);
  }
  // (Part 7) who a move plays on: every Sim selected who can (not a pet, a child of Babies' or a locked Sim)
  const movers = si => (Array.isArray(si) ? si : [si]).filter(i => { const a = act(i); return a?.sk && a.sim && !isPet(a) && !isKid(a) && !simRec(i).locked && !a.busy; });
  async function playMoveNow(si, key, req) {
    // (1.06 review) what plays now goes on while the move loads, and the move fades in from the moment it reached
    // once it's here: taken before the wait, the moment was drawn over meanwhile and the Sim snapped back to it.
    // (Part 7) every Sim selected plays it, in step: each their own version of it (their age and sex), all started
    // at the same moment
    const list = movers(si).filter(i => act(i).slot !== undefined);
    if (!list.length || !S.view) return stopPlay();
    const want = list.map(i => { const a = act(i); return [i, a, `${moveKey(a)}|${key}`, who(i)]; });   // (named now: an index can name someone else after an Undo)
    const ask = want.filter(([, , ck]) => !moveFrames.has(ck));
    if (!ask.length && S.busy === "Getting the animation ready") busy("");   // (0.74: an earlier fetch still under way doesn't keep its progress up)
    if (ask.length) busy("Getting the animation ready");
    const got = await Promise.all(want.map(async ([i, a, ck, nm]) => {
      let g = moveFrames.get(ck);
      if (!g) {
        moveFetching++;
        try { g = await api(moveQuery(a, "name=" + encodeURIComponent(key))); } catch (e) { g = {error: e.message}; }
        if (!--moveFetching && S.busy === "Getting the animation ready") busy("");   // (0.74: the last fetch out clears it, stale or not)
      }
      return [i, a, ck, g, nm];
    }));
    if (req !== moveReq || !S.open) return;   // (another was chosen meanwhile, or the scene closed)
    // (Part 7 review) Sims removed or swapped by an Undo meanwhile are left out quietly; only those still here count
    const here = got.filter(([i, a]) => act(i) === a && a.slot !== undefined);
    if (!here.length) return;
    const ok = here.filter(([, , , g]) => g?.anim);
    if (!ok.length) { stopPlay(); S.err = `Couldn't play that: ${lc(here.map(x => x[3]?.error).find(Boolean) || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; return sideAndTop(); }
    for (const [, , ck, g] of ok) { moveFrames.delete(ck); moveFrames.set(ck, g); }
    while (moveFrames.size > Math.max(6, ok.length * 2)) moveFrames.delete(moveFrames.keys().next().value);
    if (!S.view) return stopPlay();
    const them = ok.map(x => x[1]), spots = spotsOf(them);
    const from = new Map(them.map(a => [a, shownBones(a)]));   // (1.04: faded in from what the Sim shows, another move's moment or its pose)
    stopPlay();   // (what played meanwhile stops now)
    for (const a of them) if (spots.get(a) !== spotOf(a)) from.set(a, null);   // (a crib's hand-over that moved them: not faded from where they were)
    const runs = ok.map(([i, a, , g]) => [i, a, frameReader(g.anim)]), t0 = performance.now();
    const missed = here.filter(x => !ok.includes(x)).map(x => x[4]);
    const me = S.playing = {who: them, raf: 0, move: {key, i: ok[0][0], all: ok.map(x => x[0]), cks: new Map(ok.map(x => [x[0], x[2]])), ms: 0, at: new Map()}, loopMs: Math.max(...runs.map(([, , r]) => r.frames / r.fps * 1000))};
    place(); sideAndTop();
    if (missed.length) toast(`${missed.join(" and ")} can't do that one.`);
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      const ms = now - t0;
      for (const [i, a, r] of runs) {
        if (a.slot === undefined) continue;
        const at = r.frameAt(ms), face = r.faceAt(at), fadeMs = M.fadeMs(r.frames * 1000 / r.fps), f = from.get(a);
        let bones = r.bonesAt(at);
        if (f && ms < fadeMs) bones = M.fadePose(f, bones, ms / fadeMs, r.tree);
        if (face) S.view.express(face, a.slot);
        S.view.poseActor(a.slot, bones);
        a.shown = {bones, face};
        me.move.at.set(i, at * 1000 / r.fps);
      }
      me.move.ms = me.move.at.get(me.move.i) || 0;
      const c = cam();
      if (!S.gameFront || me.rec) S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);   // (a recording keeps drawing)
      me.raf = requestAnimationFrame(tick);
    };
    me.raf = requestAnimationFrame(tick);
  }
  // the moment it's at, as each Sim's own pose (one step of Undo for them all), to change by hand from there
  async function holdMove() {
    const m = S.playing?.move;
    if (!m) return;
    const all = (m.all || [m.i]).filter(i => !simRec(i)?.locked), was = new Map(all.map(i => [i, act(i)])), at = new Map(all.map(i => [i, m.at?.get(i) ?? m.ms]));
    stopPlay();
    const got = await Promise.all(all.map(async i => {
      const a = was.get(i);
      if (a) a.pins = null;
      try { return [i, await api(moveQuery(a, `name=${encodeURIComponent(m.key)}&tick=${at.get(i).toFixed(1)}`))]; } catch (e) { return [i, {error: e.message}]; }
    }));
    const bad = got.find(([, g]) => !g?.studio);
    if (bad) { S.err = `Couldn't keep that pose: ${lc(bad[1]?.error || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; return sideAndTop(); }
    const sks = got.map(([i, g]) => [i, M.skeleton(g.studio)]).filter(([i, sk]) => act(i) === was.get(i) && act(i).sk && sk.q.length === act(i).sk.q.length);
    if (!sks.length) return;
    await change(sks.map(([i]) => "s" + i), () => { for (const [i, sk] of sks) { const a = act(i); a.sk.q = sk.q; a.sk.t = sk.t; simRec(i).hands = ""; } });
    for (const [i] of sks) posed(act(i));
    draw(); sideAndTop();
  }
  // (Part 7, round 2) where a pose's first moment has the Sim: "stand" (on their feet, crouching too), "floor"
  // (sitting or lying on the floor) or "seat" (hips at a chair's height, feet on the floor in front). The game's
  // poses don't say, so it's read from the pose itself: the hips' height over the leg's length (1.1 standing, 0.9
  // and up crouching, about 0.5 on a chair, under 0.2 on the floor), and for a seat the feet out in front, not under
  // the hips as in a squat. Measured on the game's own 48 (12 Dec): "Sitting cross-legged" and "Lying on the floor"
  // are on the floor and the rest stand; none sits on a chair, which pose packs can.
  function poseRest(sk) {
    const W = M.world(sk), at = n => sk.at[n] !== undefined ? W[sk.at[n]]?.t : null;
    const th = ["l_thigh", "r_thigh"].map(at), ca = ["l_calf", "r_calf"].map(at), ft = ["l_foot", "r_foot"].map(at);
    if (![...th, ...ca, ...ft].every(Boolean)) return "stand";
    const d = (p, q) => M.len(M.sub(p, q)), leg = (d(th[0], ca[0]) + d(ca[0], ft[0]) + d(th[1], ca[1]) + d(ca[1], ft[1])) / 2;
    if (leg < 0.05) return "stand";
    const hips = (th[0][2] + th[1][2]) / 2 / leg, out = Math.hypot((ft[0][0] + ft[1][0] - th[0][0] - th[1][0]) / 2, (ft[0][1] + ft[1][1] - th[0][1] - th[1][1]) / 2) / leg;
    // (round 2 review) knees up, as in a chair: kneeling has the feet out behind and the knees near the floor
    const knees = (ca[0][2] + ca[1][2]) / 2 / leg;
    return hips < 0.3 ? "floor" : hips < 0.75 && out > 0.3 && knees > 0.3 ? "seat" : "stand";
  }
  // (round 2) the seat a seated pose goes on: the one they're on if it's a seat, else the nearest free seat in the
  // scene (a sofa's, loveseat's or armchair's before a dining chair), with the first way of sitting there their age
  // has; null if there's none
  function seatFor(i) {
    const a = act(i), r = simRec(i), ways = [...(isKid(a) ? [] : a.stage?.object_poses || []), ...usesOf(a)];
    const way = use => (r.seat && S.items[r.seat.item]?.use === use && ways.some(p => p[0] === r.stance && p[2] === use && !ALONG.has(p[0])) ? r.stance : "")
      || ways.find(p => p[2] === use && !ALONG.has(p[0]))?.[0];
    const fits = it => it && it.stage && !it.rec.hidden && ["sit", "dine"].includes(it.use) && way(it.use);
    if (r.seat && fits(S.items[r.seat.item])) return {item: r.seat.item, slot: r.seat.slot, pk: way(S.items[r.seat.item].use)};
    let best = null;
    S.items.forEach((it, k) => {
      if (!fits(it)) return;
      const p = it.rec.place, t = p.turn || 0, c = Math.cos(t), sn = Math.sin(t);
      it.slots.forEach((sl, n) => {
        // (round 2 review: a Sim lying along a sofa takes every seat on it, though they're recorded on the middle one)
        if (S.scene.sims.some((x, j) => j !== i && x.seat?.item === k && (x.seat.slot === n || ALONG.has(x.stance)))) return;
        const far = Math.hypot(p.x + c * sl[0] - sn * sl[1] - r.place.x, p.y + sn * sl[0] + c * sl[1] - r.place.y) + (it.use === "dine" ? 100 : 0);
        if (!best || far < best.far) best = {item: k, slot: n, pk: way(it.use), far};
      });
    });
    return best;
  }
  // the camera pose a Sim is in, while their pose is still as it put them (to show it chosen in Body pose)
  const camPoseNow = a => a?.camPose && a.sk && a.camPose.sig === JSON.stringify(a.sk.q) ? a.camPose.key : "";
  // (Part 7) a camera pose (or another from the old Poses list) chosen in Body pose: its first moment as the Sim's
  // own pose. (Round 2) with the seat or stance it was taken in: a seated one on a seat in the scene, if there's a
  // free one; standing and floor ones off furniture, a step in front of the seat they were on. One step of Undo.
  async function cameraPose(i, key, sel) {
    const a = act(i);
    if (sel) sel.selectedIndex = [...sel.options].findIndex(o => o.defaultSelected);
    if (!a?.sk || a.busy || simRec(i).locked || held()) return;
    busy("Getting the pose ready");
    let got;
    try { got = await api(moveQuery(a, `name=${encodeURIComponent(key)}&tick=0`)); } catch (e) { got = {error: e.message}; }
    busy("");
    if (!got?.studio) { S.err = `Couldn't use that pose: ${lc(got?.error || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; return sideAndTop(); }
    const sk = M.skeleton(got.studio);
    if (act(i) !== a || !a.sk || sk.q.length !== a.sk.q.length || simRec(i).locked) return sideAndTop();
    const rest = poseRest(sk), seat = rest === "seat" ? seatFor(i) : null;
    a.pins = null;
    const ok = await change(["s" + i], async () => {
      const r = simRec(i), stance = seat ? seat.pk : "";
      const same = r.stance === stance && (seat ? r.seat?.item === seat.item && r.seat?.slot === seat.slot : !r.seat);
      if (!same) {
        if (r.seat && !seat) {   // (off the seat: a step in front of it, facing the same way)
          const t = r.place.turn || 0;
          r.place.x -= Math.sin(t) * 0.6; r.place.y += Math.cos(t) * 0.6;
        }
        r.stance = stance; r.with = ""; r.seat = seat ? {item: seat.item, slot: seat.slot} : null; a.pending = null;
        if (seat) seatPlace(i);
        await refresh();
      }
      if (act(i) !== a || !a.sk || a.sk.q.length !== sk.q.length) return;
      // (on a seat, the hips where the seat's own way of sitting has them, so they sit on it)
      const rt = sk.at.root_trans;
      if (seat && rt !== undefined && a.start0?.t[rt]) sk.t[rt] = a.start0.t[rt].slice();
      a.sk.q = sk.q; a.sk.t = sk.t; r.hands = "";
      a.camPose = {key, sig: JSON.stringify(a.sk.q)};
    });
    if (!S.open || act(i) !== a) return;
    posed(a); draw(); sideAndTop();
    if (ok && rest === "seat" && !seat) toast("No free seat in the scene, so they're posed where they stand. Add one under On furniture.");
  }
  // (Part 7) On furniture, "Add one and put them on it": the piece added under where they stand, turned their way,
  // and the Sim on it in its first seat, all one step of Undo
  async function addAndSit(i, key, pk, model = "") {
    const r0 = simRec(i);
    if (!r0 || r0.locked) return sideAndTop();
    let ok = false;
    await change(["items", "s" + i], async () => {
      const it = await newItem(key, model);   // (round 2: a crib in the style chosen)
      if (!it) return;
      const r = simRec(i), k = S.scene.items.length - 1, sl = it.slots?.[0];
      if (sl) {   // (its first seat where the Sim stands, so they stay put and face the same way)
        const t = (r.place.turn || 0) - (sl[3] || 0), c = Math.cos(t), sn = Math.sin(t);
        Object.assign(it.rec.place, {x: r.place.x - (c * sl[0] - sn * sl[1]), y: r.place.y - (sn * sl[0] + c * sl[1]), turn: t});
      }
      r.seat = {item: k, slot: 0}; r.stance = pk; r.with = ""; act(i).pending = null;
      seatPlace(i);
      await refresh();
      ok = true;
    });
    if (ok) { render(); fit(); } else sideAndTop();   // (a piece added: the view takes it in, as Add… does)
  }
  // (0.39) a timeline started from a game animation: up to eight of its moments (spread over it, a quarter of a second
  // apart at least) as each Sim's timeline poses, from the playhead on; the timeline then plays them smoothly.
  // (Part 7) for every Sim it's playing on, in one step of Undo
  async function moveToKeys() {
    const m = S.playing?.move;
    if (!m) return;
    const all = (m.all || [m.i]).filter(i => !simRec(i)?.locked).map(i => [i, act(i)]).map(([i, a]) => [i, a, moveFrames.get(m.cks?.get(i) ?? `${moveKey(a)}|${m.key}`)])
      .filter(([, a, got]) => a?.sk && typeof got?.ticks === "number");
    if (!all.length) return;
    stopPlay();
    const at0 = Math.round(S.time * 100) / 100;
    const plan = all.map(([i, a, got]) => {
      const ms = got.ticks, n = ms > 0 ? Math.max(2, Math.min(8, Math.floor(ms / 250) + 1)) : 1;   // (a still pose: one)
      return [i, a, ms, [...Array(n).keys()].map(j => n > 1 ? j * ms / (n - 1) : 0).filter(t => at0 + t / 1000 <= 60)];
    });
    const room = () => {   // (asked again when the poses are written: the timeline may have changed meanwhile)
      const keep = new Map();
      for (const [i, , ms, ticks] of plan) {
        const have = keysOf(i).filter(k => k.at < at0 - 0.05 || k.at > at0 + ms / 1000 + 0.05);
        if (have.length + ticks.length > 30) return [null, "A Sim can have up to 30 poses on the timeline."];
        keep.set(i, have);
      }
      const total = S.scene.sims.reduce((t, r, j) => t + (keep.has(j) ? keep.get(j).length : (r.keys || []).length), 0) + plan.reduce((t, p) => t + p[3].length, 0);
      if (total > 200) return [null, "A scene can have up to 200 poses on its timeline."];
      return [keep, ""];
    };
    { const [ok, why] = room(); if (!ok) return toast(why, true); }
    busy("Putting it on the timeline");
    const poses = new Map();
    try {
      for (const [i, a, , ticks] of plan) {
        const list = [];
        for (const t of ticks) {
          const r = await api(moveQuery(a, `name=${encodeURIComponent(m.key)}&tick=${t.toFixed(1)}`));
          if (!r?.studio) throw new Error(r?.error || "the tracker didn't answer");
          list.push([t, M.skeleton(r.studio)]);
        }
        poses.set(i, list);
      }
    } catch (e) { busy(""); S.err = `Couldn't put it on the timeline: ${lc(e.message).replace(/\.$/, "")}. Try again.`; return sideAndTop(); }
    busy("");
    if (plan.some(([i, a]) => act(i) !== a || !a.sk || poses.get(i).some(([, sk]) => sk.q.length !== a.sk.q.length))) return;
    const round = v => Math.round(v * 1e5) / 1e5;
    let why = "";
    const done = await change([...plan.map(([i]) => "s" + i), "bg"], () => {   // ("bg": the timeline's length comes back with Undo too)
      const [keep, no] = room();
      if (!keep) { why = no; return false; }
      for (const [i, , ms] of plan) {
        const r = simRec(i);
        r.keys = [...keep.get(i), ...poses.get(i).map(([t, sk]) => ({at: Math.round((at0 + t / 1000) * 100) / 100, q: sk.q.map(q => q.map(round)), t: sk.t.map(x => x.map(round)), place: {...r.place}}))].sort((x, y) => x.at - y.at);
        const end = at0 + ms / 1000;
        if (tl().len < end) tl().len = LENGTHS.find(x => x >= end) || 60;
      }
    });
    if (why) return toast(why, true);
    if (!done || !S.open) return;
    const opened = !S.anim;
    S.anim = true; S.time = at0; scrub(at0); timeBar(); sideAndTop();   // (shown at the playhead, in the first new pose)
    if (opened) onResize();
    const n = [...poses.values()].reduce((t, l) => t + l.length, 0);
    toast(n === 1 ? "Added a pose to the timeline." : `Added ${n} poses to the timeline.`);
  }
  // ---------------------------------------------------------------- (1.05, plan A) dance as the game does
  // The game's own dance choosers (gamedance.js decides each move; the clips come from studio_server's
  // game_dance_anim and game_dance_pair). Each selected Sim dances (a partner dance: the first selected leads the
  // second; a slap dance: everyone in step), each move faded into the next as the game does it when one clip runs
  // into the next (Part 2: 233 ms, a straight-line weight, centred on the end of the clip, so it starts 117 ms
  // before), fingers and bounce straight from the clips. Where a move ends somewhere else (a special's quarter turn
  // or its step to the next tile, a slap dance's turn, the slow dance's turn and step), the next move carries on from
  // there, as the game snaps the Sim to their new tile and facing: worked out from the clips themselves, the next
  // clip's start laid on the last one's end (a turn of 30 degrees or more, to the nearest eighth of a turn, or a
  // shift of a quarter of a tile or more; less is left to the fade). Stop plays the dance's own ending (Stop again
  // ends it at once); then the Sims fade back to where they stand. Nothing is saved but a partner's place.
  const GD = {clips: new Map(), mix: 0};   // (clips fetched, by Sim and name: the latest 80)
  const GD_SNAP = {turn: 30 * deg, step: 0.25};
  // (1.06 review) what a dancer's seed is made from: a second copy of one Sim gets one of its own (its count after the
  // first), so two copies don't dance in step; the first copy, and every Sim who's there once, keep the one they had
  const gdSeedKey = (a, all, key, mix) => { const n = all.filter(b => b.rec.guid === a.rec.guid).indexOf(a); return `${a.rec.guid}|${key}|${mix}${n > 0 ? "|" + n : ""}`; };
  const gdFam = () => GameDance.family(store.get("scGdFam", "rave")) || GameDance.FAMILIES[0];
  const gdMax = f => f.skill === "own" ? 3 : 10;
  // (phase 3.3) the dance skill setting: "save" (each Sim's own, the save's hidden dance skill, for the families that use
  // dance skill; the default) or one number for everyone, the override. The families with a skill of their own (fire,
  // poplocking) keep their number: the save's tokens for those aren't on the game's 0-3 scale as far as is known.
  const gdSetting = f => f.skill === "own" ? Math.max(0, Math.min(3, Math.round(+store.get("scGdOwn", 1) || 0)))
    : (v => v === null || v === "save" ? "save" : Math.max(0, Math.min(10, Math.round(+v || 0))))(store.get("scGdSkill", null));
  // a Sim's own dance skill from the save: 0 when they've never danced (no token), 5 when the save wasn't read for it
  const ownDance = a => { const h = a?.sim?.hidden; return h && typeof h === "object" ? Math.max(0, Math.min(10, Math.round(+h.dance || 0))) : 5; };
  const gdSkill = (f, a) => { const v = gdSetting(f); return v === "save" ? ownDance(a) : v; };
  // (phase 3.3, research E7) the game lays its tired face over a rave or couples rave when the Sim's Energy is under
  // 25 on its -100 to 100 scale (BHAV 0x2003, BCON 0x2005): taken from the Live link while the game plays them
  const GD_TIRED = new Set(["rave", "couples"]), TIRED_BELOW = 25;
  const LV = {got: null, at: 0, asking: null};
  const liveReading = () => {   // the Live link's reading (at most every 3 s), or null when the game isn't on a lot
    if (performance.now() - LV.at > 3000 && !LV.asking) {
      LV.asking = api("/api/live").then(r => { LV.got = r?.live || null; }).catch(() => { LV.got = null; }).finally(() => { LV.at = performance.now(); LV.asking = null; });
    }
    return LV.got;
  };
  const energyOf = a => { const lv = liveReading(), e = lv && lv.hood === S.scene.hood ? lv.sims?.[a.rec.guid]?.needs?.energy : undefined; return typeof e === "number" ? e : null; };
  const tiredFace = (face, a, f) => {
    const t = S.expressions?.tired, e = GD_TIRED.has(f.key) ? energyOf(a) : null;
    if (!t || e === null || e >= TIRED_BELOW) return face;
    const w = {...(face || {})};
    for (const [k, v] of Object.entries(t)) w[k] = (w[k] || 0) + v;
    return w;
  };
  // (each Sim's bone numbers for where a clip stands and which way it faces)
  const gdNums = a => { const n = k => (a.sk.at[k] !== undefined ? a.sk.num[a.sk.at[k]] : -1); return {root: n("root_trans") >= 0 ? n("root_trans") : n("pelvis"), l: n("l_thigh"), r: n("r_thigh")}; };
  // where a clip's root is at a frame (in the clip's own space) and which way it faces (the angle of the line from
  // the left thigh to the right: 0 when facing ahead)
  function gdRoot(r, at, nums) {
    const b = r.bonesAt(at), R = b[nums.root], L = b[nums.l], Rt = b[nums.r];
    return {x: R ? R.t[0] : 0, y: R ? R.t[1] : 0, th: L && Rt ? Math.atan2(Rt.t[1] - L.t[1], Rt.t[0] - L.t[0]) : 0};
  }
  const gdRun = (a, anim) => { const r = frameReader(anim), nums = gdNums(a); return {r, len: r.frames / r.fps * 1000, first: gdRoot(r, 0, nums), last: gdRoot(r, r.frames - 1, nums)}; };
  async function gdClip(a, name, mirror) {
    const k = `${moveKey(a)}|${name}|${mirror ? 1 : 0}`;
    if (!GD.clips.has(k)) {
      GD.clips.set(k, api(moveQuery(a, `game=1&name=${encodeURIComponent(name)}${mirror ? "&mirror=1" : ""}`)).then(got => {
        if (!got?.anim) throw new Error(got?.error || "the tracker didn't answer");
        return got.anim;
      }));
      while (GD.clips.size > 80) GD.clips.delete(GD.clips.keys().next().value);
    }
    try { return gdRun(a, await GD.clips.get(k)); } catch (e) { GD.clips.delete(k); throw e; }
  }
  async function gdPairClip(A, B, na, nb) {
    const k = `pair|${ageCode(A)}${sexOf(A)}|${ageCode(B)}${sexOf(B)}|${na}|${nb}`;
    if (!GD.clips.has(k)) {
      GD.clips.set(k, api(`/api/studio/gamedancepair.json?${new URLSearchParams({a: na, b: nb, aa: ageCode(A), sa: sexOf(A), ab: ageCode(B), sb: sexOf(B)})}`).then(got => {
        if (!got?.a || !got?.b) throw new Error(got?.error || "the tracker didn't answer");
        return got;
      }));
      while (GD.clips.size > 80) GD.clips.delete(GD.clips.keys().next().value);
    }
    try { const got = await GD.clips.get(k); return {runs: [gdRun(A, got.a), gdRun(B, got.b)], dist: got.dist}; } catch (e) { GD.clips.delete(k); throw e; }
  }
  // a clip's bones carried to where the dance has taken the Sim (T: a turn about their up direction and a shift, in
  // their own space)
  function gdPlaced(bones, T) {
    if (!T.yaw && !T.x && !T.y) return bones;
    const q = M.axisQ([0, 0, 1], T.yaw), out = [];
    bones.forEach((b, n) => { if (b) { const t = M.qrot(q, b.t); out[n] = {q: M.qmul(q, b.q), t: [t[0] + T.x, t[1] + T.y, t[2]]}; } });
    return out;
  }
  // the next clip laid on where the last one ended (see above): T for the next clip, from the last one's T. The turn
  // is the last clip's own, start to end (the stance differs from pose to pose, so a hip line is only compared
  // within one clip); the place is the next clip's start root laid on the last one's end.
  function gdSnap(T, prev, start) {
    const end = prev.last;
    let rel = M.wrap(end.th - prev.first.th);
    rel = Math.abs(rel) >= GD_SNAP.turn ? Math.round(rel / (Math.PI / 4)) * Math.PI / 4 : 0;
    const c0 = Math.cos(T.yaw), s0 = Math.sin(T.yaw), pe = [c0 * end.x - s0 * end.y + T.x, s0 * end.x + c0 * end.y + T.y];
    const yaw = M.wrap(T.yaw + rel), c = Math.cos(yaw), s = Math.sin(yaw), rs = [c * start.x - s * start.y, s * start.x + c * start.y];
    if (!rel && Math.hypot(pe[0] - rs[0] - T.x, pe[1] - rs[1] - T.y) < GD_SNAP.step) return T;
    return {yaw, x: pe[0] - rs[0], y: pe[1] - rs[1]};
  }
  // where a dancing Sim is in the room and which way they face (radians, 0 along x), as their move ends
  function gdWhere(u, k) {
    const a = u.who[k], seg = u.segs[u.segs.length - 1], run = seg?.runs[k], p = a.rec.place, T = run?.T || {yaw: 0, x: 0, y: 0};
    const e = run ? run.last : {x: 0, y: 0, th: 0}, c0 = Math.cos(T.yaw), s0 = Math.sin(T.yaw);
    const lx = c0 * e.x - s0 * e.y + T.x, ly = s0 * e.x + c0 * e.y + T.y, c = Math.cos(p.turn || 0), s = Math.sin(p.turn || 0);
    return {x: p.x + c * lx - s * ly, y: p.y + s * lx + c * ly, face: (p.turn || 0) + T.yaw + Math.PI / 2};   // (facing as the game has the Sim: snapped)
  }
  // what a solo rave's specials see (gamedance.js ctx): the other Sims dancing the same dance within 2 tiles (the
  // game counts tiles: here the larger of the two room distances, rounded), by direction clockwise from ahead
  function gdCtx(u, units) {
    const me = gdWhere(u, 0), around = Array(8).fill(0), tile = d => Math.max(Math.abs(d[0]), Math.abs(d[1]));
    for (const v of units) {
      if (v === u || v.fam.key !== u.fam.key) continue;
      v.who.forEach((_, k) => {
        const o = gdWhere(v, k), d = [o.x - me.x, o.y - me.y];
        if (tile(d) >= 2.5 || Math.hypot(...d) < 1e-3) return;
        around[((Math.round(-M.wrap(Math.atan2(d[1], d[0]) - me.face) / (Math.PI / 4)) % 8) + 8) % 8]++;
      });
    }
    const side = s => { const x = me.x + Math.cos(me.face - s * Math.PI / 2), y = me.y + Math.sin(me.face - s * Math.PI / 2);   // (the tile a step goes to: free of every Sim)
      return S.actors.some(b => b !== u.who[0] && b.rec?.place && Math.hypot(b.rec.place.x - x, b.rec.place.y - y) < 0.6); };
    const turn = ((me.face % (Math.PI / 2)) + Math.PI / 2) % (Math.PI / 2);
    return {around, cardinal: Math.min(turn, Math.PI / 2 - turn) < 6 * deg, blockedRight: side(1), blockedLeft: side(-1), outgoing: u.who[0].sim?.personality?.outgoing ?? null};
  }
  // the next move of a unit (gamedance.js), its queue first; null when the dance is over
  function gdPick(u, units) {
    if (u.queue.length) { u.marks = null; return u.queue.shift(); }
    if (u.done) return null;
    if (u.stopping) { u.done = true; return null; }
    u.marks = u.chs.map(c => c.mark?.());   // (each chooser's state before this pick: Stop drops it and ends from here)
    const mv = u.kind === "group" ? u.chs.map(c => c.next()) : u.chs[0].next(u.fam.key === "rave" ? gdCtx(u, units) : null);
    if (!mv || (Array.isArray(mv) && mv.some(m => !m))) { u.stopping = true; u.queue = gdEnd(u); return gdPick(u, units); }
    if ([mv].flat().some(m => m.ends)) u.done = true;
    return mv;
  }
  const gdEnd = (u, marks = null) => u.kind === "group" ? (e => (e[0]?.length ? e[0].map((_, j) => e.map(x => x[j] || x[0])) : []))(u.chs.map((c, j) => c.end(marks?.[j])))
    : u.chs[0].end(marks?.[0]);
  // a move's clips for each of the unit's Sims, ready to play: {len, runs: [{r, len, first, last}]}
  async function gdLoad(u, mv) {
    if (u.kind === "pair") { const got = await gdPairClip(u.who[0], u.who[1], mv.a, mv.b); return {runs: got.runs, len: Math.max(...got.runs.map(x => x.len)), mv}; }
    const ms = u.kind === "group" ? mv : [mv], runs = await Promise.all(u.who.map((a, k) => gdClip(a, ms[k].a, ms[k].mirror)));
    return {runs, len: Math.max(...runs.map(x => x.len)), mv};   // (a group in step: the longest sets the pace, the rest hold)
  }
  function gdQueueNext(u, units, me) {
    const mv = gdPick(u, units);
    if (!mv) { u.next = null; return; }
    const p = u.next = {mv, ready: null, err: null};
    gdLoad(u, mv).then(x => { p.ready = x; }).catch(e => { p.err = e; if (S.playing === me && u.next === p) { u.done = true; u.next = null; S.err = `Couldn't play that dance: ${lc(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`; sideAndTop(); } });
  }
  async function gameDance() {
    const f = gdFam(), si = selSims(), ok = si.filter(i => { const a = act(i); return a?.sk && a.slot !== undefined && a.sim && !isPet(a) && !isKid(a) && grown(ageCode(a)) && !a.rec.locked && !a.busy; });
    const no = msg => { toast(msg, true); sideAndTop(); };
    if (!ok.length) return no("Select a teen or older to dance.");
    if (ok.some(i => seated(act(i)))) return no("Stand them up to dance: they're seated or in a couple pose.");
    if (ok.some(i => copiedMoves(simRec(i)).length)) return no("A Sim has a movement copied from a video, which would play instead: remove it to dance.");
    if (f.pair && ok.length !== 2) return no(`${f.label} is for two Sims: select two, the first to lead.`);
    if (f.same && ageCode(act(ok[0])) !== ageCode(act(ok[1]))) return no("The classic dance is for two Sims of the same age, as in the game.");
    clearTimeout(moveTimer); ++moveReq;
    const from = new Map(ok.map(i => [act(i), shownBones(act(i))])), spots = spotsOf(ok.map(act));
    stopPlay();
    const mix = ++GD.mix;
    liveReading();   // (asked now, so the first moves already know who's tired)
    // (phase 3.3) each Sim at their own skill (a couple at the lead's, who chooses the moves)
    const mk = (a, extra = {}) => f.make({seed: GameDance.seedOf(gdSeedKey(a, ok.map(act), f.key, mix)), skill: gdSkill(f, a), personality: a.sim?.personality || null, isChild: ageCode(a) === 1, ...extra});
    let units;
    if (f.pair) {
      const [i, j] = ok, A = act(i), B = act(j);
      // (the second Sim faces the first the game's social distance away, sized to the two, as the partner dances
      // start: kept, with Undo; the first move is fetched first, which gives the distance)
      const ch = mk(A), m0 = ch.first()[0] || null;
      let dd = 0.7;
      if (m0) {
        busy(`Getting ${A.sim.first} and ${B.sim.first} ready`);
        try { dd = (await gdPairClip(A, B, m0.a, m0.b)).dist; } catch (e) { busy(""); return no(`Couldn't play that dance: ${lc(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again.`); }
        busy("");
      }
      // (1.06 review) the scene can change while the first move loads (an Undo takes away a Sim before these two, so
      // their places in the list move): the same two, as playPair checks, or nobody is moved
      if (act(i) !== A || act(j) !== B || !S.open) return sideAndTop();
      const pa = simRec(i).place, t = pa.turn || 0;
      if (typeof dd !== "number") dd = 0.7;
      await change(["s" + j], () => { simRec(j).seat = null; Object.assign(simRec(j).place, {x: pa.x - dd * Math.sin(t), y: pa.y + dd * Math.cos(t), turn: M.wrap(t + Math.PI)}); });
      if (act(i) !== A || act(j) !== B || !S.open) return;
      unmoved(from, spots);   // (the partner brought to face the lead)
      render();
      units = [{fam: f, kind: "pair", who: [A, B], chs: [ch]}];
    } else if (f.key === "slap") {
      const group = GameDance.seedOf(`slap|${mix}|${ok.map(i => simRec(i).guid).join(",")}`);
      units = [{fam: f, kind: "group", who: ok.map(act), chs: ok.map(i => mk(act(i), {group}))}];
    } else units = ok.map(i => ({fam: f, kind: "solo", who: [act(i)], chs: [mk(act(i))]}));
    for (const u of units) { u.segs = []; u.queue = [...(u.kind === "group" ? (e => e[0].map((_, j) => e.map(x => x[j] || x[0])))(u.chs.map(c => c.first())) : u.chs[0].first())]; u.done = false; u.stopping = false; u.next = null; }
    const who = units.flatMap(u => u.who), t0 = performance.now();
    const me = S.playing = {who, raf: 0, gd: {units, fam: f}, loopMs: 0};
    for (const u of units) gdQueueNext(u, units, me);
    place(); sideAndTop();
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      const ms = now - t0;
      let live = 0;
      for (const u of units) {
        // the next move starts as this one is about to end (centred on its end), or as soon as it's ready
        const cur = u.segs[u.segs.length - 1], n = u.next;
        if (n?.ready) {
          const F = cur ? Math.min(M.fadeMs(cur.len), M.fadeMs(n.ready.len)) : M.fadeMs(n.ready.len), due = cur ? cur.t0 + cur.len - F / 2 : 0;
          if (ms >= due) {
            const runs = n.ready.runs.map((x, k) => { const was = cur?.runs[k]; return {...x, T: was ? gdSnap(was.T, was, x.first) : {yaw: 0, x: 0, y: 0}}; });
            u.segs.push({t0: cur && ms - due < 50 ? due : ms, len: n.ready.len, F, runs, mv: n.mv});   // (late: from now, the last move held meanwhile)
            if (u.segs.length > 3) u.segs.shift();
            gdQueueNext(u, units, me);
          }
        }
        const last = u.segs[u.segs.length - 1];
        if (u.next || (last && ms < last.t0 + last.len)) live++;
        u.who.forEach((a, k) => {
          if (a.slot === undefined) return;
          let s = u.segs.length - 1;
          while (s > 0 && u.segs[s].t0 > ms) s--;
          const seg = u.segs[s];
          let bones = null, face = null;
          if (seg) {
            const run = seg.runs[k], at = Math.min(Math.max(0, ms - seg.t0) * run.r.fps / 1000, run.r.frames - 1);
            bones = gdPlaced(run.r.bonesAt(at), run.T); face = run.r.faceAt(at);
            const w = (ms - seg.t0) / seg.F;
            if (w < 1) {
              const pr = s > 0 ? u.segs[s - 1] : null, prun = pr?.runs[k];
              const fromB = prun ? gdPlaced(prun.r.bonesAt(Math.min(Math.max(0, ms - pr.t0) * prun.r.fps / 1000, prun.r.frames - 1)), prun.T) : (s === 0 && u.segs.length <= 1 ? from.get(a) : null);
              if (fromB) bones = M.fadePose(fromB, bones, w, run.r.tree);
            }
          } else bones = from.get(a);   // (the first move still on its way: as they stood)
          if (!bones) return;
          face = tiredFace(face, a, f);
          if (face) S.view.express(face, a.slot);
          S.view.poseActor(a.slot, bones);
          a.shown = {bones, face};
        });
      }
      const c = cam();
      if (!S.gameFront || me.rec) S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);
      if (!live) { stopPlay(true); sideAndTop(); return; }   // (the dance is over: back to where they stand)
      me.raf = requestAnimationFrame(tick);
    };
    me.raf = requestAnimationFrame(tick);
    const shyOnes = units.filter(u => u.kind === "solo" && u.chs[0].shy).map(u => u.who[0].sim?.first || "This Sim");
    if (shyOnes.length) toast(`${shyOnes.join(" and ")} ${shyOnes.length > 1 ? "are" : "is"} shy, so ${shyOnes.length > 1 ? "they dance" : "dances"} only the shy moves, as in the game.`);
  }
  // Stop: the dance's own ending after the move playing (the one waiting is dropped); pressed again, at once
  function gameDanceStop() {
    const g = S.playing?.gd;
    if (!g) return;
    if (g.stopping) { stopPlay(true); return sideAndTop(); }
    g.stopping = true;
    // (the move waiting is dropped: the ending is chosen from the state before it was picked, not after)
    for (const u of g.units) { if (u.done) continue; u.stopping = true; u.queue = gdEnd(u, u.next ? u.marks : null); gdQueueNext(u, g.units, S.playing); }
    sideAndTop();
  }
  function gdHtml(a) {
    const f = gdFam(), g = S.playing?.gd, dis = a.rec.locked || a.busy || (S.playing && !g);
    const set = f.skill ? gdSetting(f) : null, own = f.skill === "own";
    const skill = f.skill ? `<label class="sc-field"><span>${own ? "Skill at this dance" : "Dance skill"}</span><select id="scGdSkill" title="${own ? "This dance's own skill, 0 to 3" : "Each Sim's own from the save, or one for everyone"}"${dis ? " disabled" : ""}>`
      + (own ? "" : `<option value="save"${set === "save" ? " selected" : ""}>Each Sim's own, from the save</option>`)
      + [...Array(gdMax(f) + 1).keys()].map(v => `<option value="${v}"${v === set ? " selected" : ""}>${own ? v : v + " for everyone"}</option>`).join("") + `</select></label>` : "";
    const why = (f.pair ? "Select two Sims: the first leads." : f.key === "slap" ? "Everyone selected dances in step." : f.key === "rave" ? "Dancers near each other turn and step as in the game." : "Each selected Sim dances.")
      + (GD_TIRED.has(f.key) ? " A Sim whose Energy is under 25 in the game looks tired." : "");
    return `<details class="sc-more" data-sc-fold="gamedance"${(store.get("scFolds", {}).gamedance ?? true) ? " open" : ""}><summary>Dance as the game does</summary>`
      + `<label class="sc-field"><span>Dance</span><select id="scGdFam"${dis ? " disabled" : ""}>${GameDance.FAMILIES.map(x => `<option value="${x.key}"${x.key === f.key ? " selected" : ""}>${esc(x.label)}</option>`).join("")}</select></label>`
      + skill
      + `<div class="sc-tools"><button type="button" class="btn small primary" id="scGdGo"${dis ? " disabled" : ""} title="The game's own moves, chosen as the game chooses them">Dance</button>`
      + `<button type="button" class="btn small" id="scGdStop"${g ? "" : " disabled"} title="${g?.stopping ? "Stop at once" : "Finish with the dance's own ending"}">${g?.stopping ? "Stop now" : "Stop"}</button></div>`
      + `<p class="hint">${why}</p></details>`;
  }

  // (0.40) Our own dances, not the game's: each a run of beats, every beat the hands' places (from the shoulders,
  // chest or hips, in an adult's measurements scaled to the Sim as quick poses do: x to their right, y forward, z up),
  // a sway of the hips (feet kept where they stand) and a turn of the head. Choosing one puts its beats on the
  // timeline from the playhead, as timeline poses to change by hand, and plays it.
  const OUR_DANCES = [["floss", "Floss", 0.3], ["macarena", "Macarena steps", 0.42], ["ymca", "YMCA", 0.5], ["robot", "The Robot", 0.45]];
  function ourBeats(kind) {
    // hand: [from ("sh" own shoulder, "C" chest, "P" hips, "H" head), x, y, z, elbow pole out, y, z (from the shoulder;
    // "out" is away from the body on that arm's own side, so one number does for both arms)]
    const S_ = (x, y, z, px = 0.4, py = -0.2, pz = -0.3) => ["sh", x, y, z, px, py, pz];
    const C_ = (x, y, z, px = 0.35, py = 0.2, pz = -0.4) => ["C", x, y, z, px, py, pz];
    const P_ = (x, y, z, px = 0.3, py = -0.3, pz = -0.3) => ["P", x, y, z, px, py, pz];
    const H_ = (x, y, z) => ["H", x, y, z, 0.5, 0, 0.1];
    if (kind === "floss") {   // (both arms swung to one side, one in front of the hips and one behind, the hips the other way)
      const right = {r: P_(0.42, -0.14, -0.16), l: P_(0.18, 0.2, -0.14), hips: -0.07}, left = {r: P_(-0.18, 0.2, -0.14), l: P_(-0.42, -0.14, -0.16), hips: 0.07};
      return [right, left, {...right, r: P_(0.42, 0.14, -0.16), l: P_(0.18, -0.2, -0.14)}, {...left, r: P_(-0.18, -0.2, -0.14), l: P_(-0.42, 0.14, -0.16)}, right, left, right, left];
    }
    if (kind === "macarena") {   // (one arm then the other: forward, turned over, to the other shoulder, behind the head, to the other hip, own hip, then a sway)
      const down = {r: P_(0.24, 0.02, -0.12), l: P_(-0.24, 0.02, -0.12)}, out = s => S_(s * 0.12, 0.6, -0.05, 0.3, -0.1, -0.4);
      const steps = [{r: out(1)}, {l: out(-1)}, {r: out(1)}, {l: out(-1)}, {r: C_(-0.14, 0.12, 0.1)}, {l: C_(0.14, 0.12, 0.1)},
                     {r: H_(0.05, -0.1, 0.02)}, {l: H_(-0.05, -0.1, 0.02)}, {r: P_(-0.1, 0.14, -0.02)}, {l: P_(0.1, 0.14, -0.02)},
                     {r: P_(0.14, -0.14, 0.0)}, {l: P_(-0.14, -0.14, 0.0)}];
      let have = {...down};
      const out2 = steps.map(st => (have = {...have, ...st, hips: 0}));
      const last = out2.at(-1);
      return [...out2, {...last, hips: 0.06}, {...last, hips: -0.06}, {...last, hips: 0.06}];
    }
    if (kind === "ymca") {   // (Y: arms up and out; M: hands on the head; C: both arms to one side; A: hands together above)
      const Y = {r: S_(0.32, 0.05, 0.5, 0.6, 0, 0.1), l: S_(-0.32, 0.05, 0.5, 0.6, 0, 0.1)};
      const Mm = {r: H_(0.06, 0, 0.12), l: H_(-0.06, 0, 0.12)};
      const Cc = {r: S_(-0.05, 0.15, 0.5, 0.3, 0.2, 0.3), l: C_(-0.3, 0.2, -0.05, 0.5, 0.2, -0.3)};
      const A = {r: H_(0.03, 0.05, 0.32), l: H_(-0.03, 0.05, 0.32)};
      return [Y, Y, Mm, Mm, Cc, Cc, A, A];
    }
    // the Robot: stiff square arms, a forearm up and the other down by turns, the head snapping round
    const up = s => S_(s * 0.18, 0.28, 0.02, 0.6, -0.1, -0.2), low = s => S_(s * 0.18, 0.3, -0.3, 0.6, -0.1, -0.4);
    return [{r: up(1), l: low(-1), head: 25}, {r: up(1), l: low(-1), head: 25}, {r: low(1), l: up(-1), head: -25}, {r: low(1), l: up(-1), head: -25},
            {r: up(1), l: up(-1), head: 0}, {r: up(1), l: up(-1), head: 0}, {r: low(1), l: low(-1), head: 25}, {r: low(1), l: low(-1), head: -25}];
  }
  function chooseOurDance(si, kind) {   // (as the game's are chosen: arrowing past one doesn't put it on the timeline)
    clearTimeout(moveTimer);
    const req = ++moveReq;
    busy("");
    moveTimer = setTimeout(() => { if (req === moveReq) ourDance(si, kind); }, 250);
  }
  // one Sim's poses for one of our dances, from the playhead: [poses, the times], or a reason they can't
  function ourPoses(i, kind, at0) {
    const a = act(i), r = simRec(i), d = OUR_DANCES.find(x => x[0] === kind);
    if (!a?.sk || !d || isPet(a) || r.locked || a.busy) return "";
    if (seated(a)) return `Stand ${who(i)} up to dance: they're seated or in a couple pose.`;
    if (copiedMoves(r).length) return `${who(i)} has a movement copied from a video, which would play instead: remove it to dance.`;
    const beats = ourBeats(kind), step = d[2];
    const ats = beats.map((_, j) => Math.round((at0 + j * step) * 100) / 100).filter(t => t <= 60);
    if (ats.length < 2) return "Move the playhead earlier so the dance fits in the 60 seconds.";
    const base = M.copySk(a.sk), W0 = M.world(base), at = n => base.at[n] !== undefined ? W0[base.at[n]].t : null;
    const P = at("pelvis"), C = at("spine2") || P, H = at("head") || C;
    if (!P) return "";
    const k = Math.max(0.35, Math.min(1.2, (P[2] - (at("l_foot")?.[2] ?? 0)) / 1.05));
    const feet = ["l_foot", "r_foot"].map(f => [f, at(f)]);
    const poses = beats.slice(0, ats.length).map(b => {
      const sk = M.copySk(base);
      if (b.hips && base.at.root_trans !== undefined) {   // (the hips sway; the feet stay where they stand)
        sk.t[base.at.root_trans] = [sk.t[base.at.root_trans][0] + b.hips * k, sk.t[base.at.root_trans][1], sk.t[base.at.root_trans][2]];
        for (const [f, was] of feet) if (was) M.reach(sk, ...limbOf(a, f), was);
      }
      const W = M.world(sk), from = {P: W[sk.at.pelvis].t, C: sk.at.spine2 !== undefined ? W[sk.at.spine2].t : W[sk.at.pelvis].t, H: sk.at.head !== undefined ? W[sk.at.head].t : W[sk.at.pelvis].t};
      for (const sd of ["l", "r"]) {
        const h = b[sd], sh = sk.at[sd + "_upperarm"] !== undefined ? W[sk.at[sd + "_upperarm"]].t : from.C;
        if (!h || sk.at[sd + "_hand"] === undefined) continue;
        const o = h[0] === "sh" ? sh : from[h[0]];
        const out = sd === "l" ? -1 : 1;
        M.reach(sk, ...limbOf(a, sd + "_hand"), [o[0] + h[1] * k, o[1] + h[2] * k, o[2] + h[3] * k], [sh[0] + out * h[4] * k, sh[1] + h[5] * k, sh[2] + h[6] * k]);
      }
      if (b.head && sk.at.head !== undefined) M.turnWorld(sk, sk.at.head, [0, 0, 1], b.head * deg);
      limit({...a, sk});
      return sk;
    });
    return {poses, ats, step, head: beats.some(b => b.head)};
  }
  // (Part 7) every Sim selected who can dance it: the same beats from the same moment, in one step of Undo
  async function ourDance(si, kind) {
    const d = OUR_DANCES.find(x => x[0] === kind), list = Array.isArray(si) ? si : [si];
    if (!d) return;
    const no = msg => { toast(msg, true); sideAndTop(); };   // (the list drawn again, so the same dance can be chosen again)
    stopPlay();
    const at0 = Math.round(S.time * 100) / 100;
    const made = list.map(i => [i, ourPoses(i, kind, at0)]), go = made.filter(([, m]) => typeof m === "object");
    const why0 = made.map(([, m]) => m).find(m => typeof m === "string" && m);
    if (!go.length) return why0 ? no(why0) : undefined;
    const round = v => Math.round(v * 1e5) / 1e5;
    let why = "";
    const done = await change([...go.map(([i]) => "s" + i), "bg"], () => {
      const keep = new Map();
      for (const [i, m] of go) {
        const end = m.ats.at(-1), have = keysOf(i).filter(x => x.at < at0 - 0.05 || x.at >= end + m.step - 0.01);   // (what was in its span makes way for it)
        if (have.length + m.poses.length > 30) { why = "A Sim can have up to 30 poses on the timeline."; return false; }
        keep.set(i, have);
      }
      if (S.scene.sims.reduce((t, x, j) => t + (keep.has(j) ? keep.get(j).length : (x.keys || []).length), 0) + go.reduce((t, [, m]) => t + m.poses.length, 0) > 200) { why = "A scene can have up to 200 poses on its timeline."; return false; }
      for (const [i, m] of go) {
        const r = simRec(i), end = m.ats.at(-1);
        if (m.head) r.look = "";   // (a head turned by the dance no longer looks at anything)
        r.keys = [...keep.get(i), ...m.poses.map((sk, j) => ({at: m.ats[j], q: sk.q.map(q => q.map(round)), t: sk.t.map(x => x.map(round)), place: {...r.place}}))].sort((x, y) => x.at - y.at);
        if (tl().len < end + m.step) tl().len = LENGTHS.find(x => x >= end + m.step) || 60;
      }
    });
    if (why) return no(why);
    if (!done || !S.open) return sideAndTop();
    const opened = !S.anim;
    S.anim = true; S.time = at0; scrub(at0); timeBar(); sideAndTop();
    if (opened) onResize();
    const n = go[0][1].poses.length;
    toast(go.length > 1 ? `${d[1]} is on the timeline for ${go.map(([i]) => who(i)).join(" and ")}, ${n} poses each.` : `${d[1]} is on the timeline as ${n} poses.`);
    if (why0) toast(why0, true);
    playTimeline();
  }
  // (Part 7) the Moves tab: Dances (first) and Other moves, a Find box and one list; a choice plays on every Sim
  // selected who can, in step
  const MOVE_TABS = [["dances", "Dances"], ["moves", "Other moves"]];
  function movesHtml(si) {
    const able = si.filter(i => { const a = act(i); return a?.sim && a.stage && !isPet(a) && !isKid(a); }), a = act(able[0]);
    if (!a) return "";
    const list = movesOf(a);
    if (!list) return `<p class="hint">Reading the game's dances and moves…</p>`;
    if (list.error) return `<p class="hint">Couldn't list the game's dances and moves: ${esc(lc(list.error).replace(/\.$/, ""))}. Try again in a moment.</p>`;
    const tab = MOVE_TABS.some(x => x[0] === S.moveTab) ? S.moveTab : "dances", find = S.moveFind.trim().toLowerCase();
    const ours = tab === "dances" ? OUR_DANCES.map(([k, t]) => ["ours:" + k, "dances", "Our own (made in Studio)", t]) : [];
    const shown = [...list, ...ours].filter(x => x[1] === tab && (!find || (x[2] + " " + x[3]).toLowerCase().includes(find)));
    const groups = [...new Set(shown.map(x => x[2]))];
    const playing = S.playing?.move, mine = playing && able.some(i => (playing.all || [playing.i]).includes(i));
    const can = movers(able).length, several = able.length > 1;
    const dis = !can || (S.playing && !playing && !S.playing.gd);
    return `<div class="sc-seg" role="group" aria-label="Dances and moves">${MOVE_TABS.map(([k, t]) => `<button type="button" class="chip-btn${tab === k ? " on" : ""}" data-sc-movetab="${k}" aria-pressed="${tab === k}">${t}</button>`).join("")}</div>`
      + (tab === "dances" ? gdHtml(a) : "")
      + `<label class="sc-field"><span class="sr">Find</span><input type="search" id="scMoveFind" placeholder="${tab === "dances" ? "Find a dance" : "Find a move"}" value="${esc(S.moveFind)}" aria-label="${tab === "dances" ? "Find a dance" : "Find a move"}"></label>`
      + (shown.length ? `<select id="scMove" size="8" aria-label="${tab === "dances" ? "Dances" : "Other moves"}"${dis ? " disabled" : ""}>`
        + groups.map(g => `<optgroup label="${esc(g)}">${shown.filter(x => x[2] === g).map(x => `<option value="${esc(x[0])}"${playing?.key === x[0] ? " selected" : ""}>${esc(x[3])}</option>`).join("")}</optgroup>`).join("") + `</select>`
        : `<p class="hint">Nothing here matches.</p>`)
      + (several ? `<p class="hint">Everyone selected ${tab === "dances" ? "dances" : "moves"}, in step.</p>` : "")
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMoveStop"${playing || S.playing?.gd ? "" : " disabled"}>Stop</button>`
      + `<button type="button" class="btn small primary" id="scMoveHold"${mine ? "" : " disabled"} title="Keep the pose they're in now, to change by hand">Hold this moment</button>`
      + `<button type="button" class="btn small" id="scMoveKeys" title="Its poses as timeline poses, from the playhead on"${mine ? "" : " disabled"}>Put it on the timeline</button></div>`
      + (several ? "" : `<p class="hint">The game's own animations, and any in your Downloads; choosing one plays it.</p>`);
  }


  // ---------------------------------------------------------------- own animations (step 6, E4)
  // Each Sim can have poses at points on a timeline (rec.keys: [{at: seconds, q, t: their skeleton's turns and
  // places, place}]); Scene moves smoothly between them (each bone turned the shorter way round, eased in and out of
  // every pose), once or round and round. A Sim with no poses on the timeline stays as posed. While it plays, Sims
  // can look alive (G13): breathing in their chest and blinking now and then (ours: the game's "kBlinkOnTime" and
  // "kBlinkOffTime", read at Code.c:1177375, turned out to be its interface's flashing, kBlinkOnTime=500 in the
  // UI package, not Sims' eyes; the game blinks with its face animations, "Natural, blinking" and so on).
  // Sound (step 9): one sound for each Sim on the timeline, from the game's own (voices, music, effects) or the
  // player's (a file or the microphone), with lip sync from how loud it is and where its sound sits (ours)
  const SND = {ctx: null, bufs: new Map(), sizes: new Map(), sets: null, own: null, hear: null, hearN: 0, rec: null};
  const SOUND_KEEP = 24e6;   // (decoded sounds kept: about 24 million samples, 96 MB, a few minutes of music)
  const audioCtx = () => (SND.ctx ||= new (window.AudioContext || window.webkitAudioContext)());
  const soundUrl = src => src.startsWith("own:") ? `/api/studio/mysound?id=${src.slice(4)}`
    : src.startsWith("voice:") ? (([, code, mood, secs, seed]) => `/api/studio/voicerun.wav?code=${code}&mood=${mood}&secs=${secs}&seed=${seed}`)(src.split(":"))
    : `/api/studio/sound/${src.split(":")[1]}/${src.split(":")[2]}.wav`;
  const SOUND_GROUPS = [["voice", "Voices"], ["music", "Music and radio"], ["sfx", "Sound effects"], ["other", "Other sounds"]];
  function soundBuf(src) {
    if (SND.bufs.has(src)) return SND.bufs.get(src);
    const p = (async () => {
      let r;
      try { r = await fetch(soundUrl(src)); } catch { throw new Error("the tracker isn't answering"); }
      if ((r.headers.get("Content-Type") || "").startsWith("application/json") || !r.ok) {
        const j = await r.json().catch(() => ({}));
        throw new Error(String(j.error || "the tracker didn't send it").replace(/^Couldn't play that sound: /, "").replace(/\. Try again\.$|\.$/, ""));
      }
      try { return await audioCtx().decodeAudioData(await r.arrayBuffer()); }
      catch { throw new Error("this window can't play that kind of sound"); }
    })();
    SND.bufs.set(src, p);
    p.then(buf => {
      SND.sizes.set(src, buf.length * buf.numberOfChannels);
      let total = [...SND.sizes.values()].reduce((x, y) => x + y, 0);
      for (const k of [...SND.sizes.keys()]) {   // (the oldest go first; the one just made stays)
        if (total <= SOUND_KEEP || k === src) continue;
        total -= SND.sizes.get(k); SND.sizes.delete(k); SND.bufs.delete(k);
      }
    }, () => { SND.bufs.delete(src); SND.sizes.delete(src); });
    return p;
  }
  // hearing one sound on its own (the picker's Play, the Sound section's Hear it); a second click stops it
  async function hear(src, btn) {
    const was = SND.hear, n = ++SND.hearN; SND.hear = null;
    if (was) { try { was.node.stop(); } catch {} was.btn?.classList.remove("on"); if (was.src === src && was.btn === btn) return; }
    const ctx = audioCtx(); ctx.resume?.();
    let buf;
    try { buf = await soundBuf(src); } catch (e) { return n === SND.hearN && toast(`Couldn't play that sound: ${lc(e.message)}. Try again.`, true); }
    if (n !== SND.hearN || !S.open) return;   // (another was asked for meanwhile, or Scene closed)
    const node = ctx.createBufferSource(); node.buffer = buf; node.connect(ctx.destination);
    const me = SND.hear = {src, btn, node};
    btn?.classList.add("on");
    node.onended = () => { if (SND.hear === me) { SND.hear = null; btn?.classList.remove("on"); } };
    node.start();
  }
  function hush() { SND.hearN++; const was = SND.hear; SND.hear = null; if (was) { try { was.node.stop(); } catch {} was.btn?.classList.remove("on"); } }
  // everything the picker started: the sound being heard, and a recording (thrown away, never saved unasked)
  function soundStop() { hush(); const r = SND.rec; if (r) { r.keep = false; try { r.stop(); } catch {} } }
  // the sounds of the Sims playing on the timeline, from this moment (again at each turn of the loop)
  function soundsFrom(me, at) {
    soundsOff(me);
    const ctx = SND.ctx, len = tl().len;
    if (!ctx || !me.bufs) return;
    for (const a of me.who) {
      const s = a.rec.sound, buf = s && me.bufs.get(s.src);
      if (!buf) continue;
      const off = at - s.at;
      if (off >= buf.duration || s.at >= len) continue;
      const node = ctx.createBufferSource(); node.buffer = buf;
      const out = node;
      if (s.lips && !isPet(a)) me.lips.set(a, lipTrack(buf));   // (1.05: worked out before it plays)
      out.connect(ctx.destination);
      if (me.dest) out.connect(me.dest);
      const when = ctx.currentTime + Math.max(0, -off);
      node.start(when, Math.max(0, off));
      node.stop(ctx.currentTime + (len - at));   // (the end of the timeline cuts it off)
      me.nodes.unshift(node);
    }
    // (0.47) the whole scene's music, under the Sims' own sounds
    const mu = S.scene.music, mbuf = mu && me.bufs.get(mu.src), moff = mu ? at - mu.at : 0;
    if (mbuf && moff < mbuf.duration && mu.at < len) {
      const node = ctx.createBufferSource(), gain = ctx.createGain(); node.buffer = mbuf;
      gain.gain.value = mu.vol ?? 0.8; node.connect(gain); gain.connect(ctx.destination);
      if (me.dest) gain.connect(me.dest);
      node.start(ctx.currentTime + Math.max(0, -moff), Math.max(0, moff));
      node.stop(ctx.currentTime + (len - at));
      me.nodes.unshift(node); me.nodes.push(gain);
    }
  }
  function soundsOff(me) {
    for (const n of me.nodes || []) {
      try { n.stop?.(); } catch {}
      try { n.disconnect(); } catch {}
    }
    me.nodes = []; me.lips?.clear();
  }
  // lip sync (ours): the jaw opens with how loud the voice is; bright sounds (ee, s) widen the mouth, dark ones
  // (oo, o) round it. (1.05, plan A) Worked out from the whole sound before it plays, 60 steps a second, as the
  // page's live reading did it (a 1,024-sample window, its loudness, and the level of 200-900 Hz against 1.8-5 kHz,
  // smoothed as the browser's analyser smooths), so a Sim mouths a sound the same way every time it plays or is
  // recorded, whatever the frame rate; read live, it differed with each run.
  const LIP_FPS = 60, LIP_N = 1024;
  const lipCache = new WeakMap();
  function lipTrack(buf) {
    if (lipCache.has(buf)) return lipCache.get(buf);
    const sr = buf.sampleRate, len = buf.length, mono = new Float32Array(len);
    for (let c = 0; c < buf.numberOfChannels; c++) { const d = buf.getChannelData(c); for (let i = 0; i < len; i++) mono[i] += d[i] / buf.numberOfChannels; }
    const frames = Math.ceil(buf.duration * LIP_FPS), open = new Float32Array(frames), wide = new Float32Array(frames);
    const win = Float32Array.from({length: LIP_N}, (_, i) => 0.42 - 0.5 * Math.cos(2 * Math.PI * i / LIP_N) + 0.08 * Math.cos(4 * Math.PI * i / LIP_N));   // (Blackman, as the analyser's)
    const re = new Float32Array(LIP_N), im = new Float32Array(LIP_N), mag = new Float32Array(LIP_N / 2), hz = sr / LIP_N;
    const bits = Math.log2(LIP_N), rev = Uint16Array.from({length: LIP_N}, (_, i) => { let r = 0; for (let b = 0; b < bits; b++) r |= ((i >> b) & 1) << (bits - 1 - b); return r; });
    const fft = () => {
      for (let i = 0; i < LIP_N; i++) { const j = rev[i]; if (j > i) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
      for (let size = 2; size <= LIP_N; size *= 2) {
        const half = size / 2, step = -2 * Math.PI / size;
        for (let s = 0; s < LIP_N; s += size) for (let k = 0; k < half; k++) {
          const c = Math.cos(step * k), sn = Math.sin(step * k), a = s + k, b = a + half;
          const tr = re[b] * c - im[b] * sn, ti = re[b] * sn + im[b] * c;
          re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti;
        }
      }
    };
    const band = (lo, hi) => { let t = 0, n = 0; for (let k = Math.floor(lo / hz); k < Math.min(mag.length, hi / hz); k++) { t += Math.max(0, Math.min(255, Math.floor(255 / 70 * (20 * Math.log10(mag[k] + 1e-12) + 100)))); n++; } return n ? t / n : 0; };
    let o = 0, w = 0;
    for (let f = 0; f < frames; f++) {
      const end = Math.min(len, Math.round((f + 1) * sr / LIP_FPS)), start = end - LIP_N;
      let sum = 0;
      for (let i = 0; i < LIP_N; i++) { const v = start + i >= 0 ? mono[start + i] : 0; sum += v * v; re[i] = v * win[i]; im[i] = 0; }
      fft();
      for (let k = 0; k < mag.length; k++) mag[k] = 0.3 * mag[k] + 0.7 * Math.hypot(re[k], im[k]) / LIP_N;
      const db = 10 * Math.log10(sum / LIP_N + 1e-10), op = Math.max(0, Math.min(1, (db + 48) / 30));
      const lo = band(200, 900), hi = band(1800, 5000), wd = op > 0.05 ? Math.max(-1, Math.min(1, (hi - lo * 0.55) / 60)) : 0;
      o += (op - o) * (op > o ? 0.6 : 0.35);   // (opens quickly, closes a little slower)
      w += (wd - w) * 0.3;
      open[f] = o; wide[f] = w;
    }
    const got = {open, wide};
    lipCache.set(buf, got);
    return got;
  }
  // a Sim's mouth at a moment of the timeline, while their sound plays with lip sync on: {open, wide} or null
  function lipsOf(a, at) {
    const tr = S.playing?.lips?.get(a), s = a.rec.sound;
    if (!tr || !s) return null;
    const f = Math.floor((at - s.at) * LIP_FPS);
    return f >= 0 && f < tr.open.length ? {open: tr.open[f], wide: tr.wide[f]} : null;
  }
  const LIP = {jaw: 0.85, lips: 0.35, corner: 0.3};   // (how far each blend shape goes at a full voice: jaw + opens, lips + lifts the upper lip, - rounds it; checked by eye)
  function withLips(face, a, at) {
    const l = lipsOf(a, at);
    if (!l || l.open < 0.01) return face;
    const f = {...(face || {})}, add = (k, v) => { f[k] = Math.max(-1, Math.min(1, (f[k] || 0) + v)); };
    add("zb_mouth", LIP.jaw * l.open);
    add("zt_mouth", LIP.lips * l.open * l.wide);
    add("l_ycorner", LIP.corner * l.open * l.wide); add("r_ycorner", LIP.corner * l.open * l.wide);
    return f;
  }
  async function soundSets() {
    if (SND.sets) return SND.sets;
    const got = await api("/api/studio/sounds");
    return (SND.sets = got.sets || []);
  }
  async function ownSounds(again = false) {
    if (SND.own && !again) return SND.own;
    const got = await api("/api/studio/mysounds");
    return (SND.own = got.sounds || []);
  }
  async function setSound(i, sound) {
    if (i === "music") { await change(["bg"], () => { S.scene.music = sound ? {src: sound.src, at: sound.at, vol: sound.vol ?? S.scene.music?.vol ?? 0.8, name: sound.name} : null; }); sideAndTop(); timeBar(); return; }
    await change(["s" + i], () => { simRec(i).sound = sound; });
    sideAndTop(); timeBar();
  }
  // (0.47) the whole scene's music: one sound under everyone's, from the timeline's start or later
  function musicHtml() {
    const m = S.scene.music;
    if (!m) return `<p class="hint">A song, the game's music or your own recording, played under the whole timeline.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMusPick">Choose music…</button></div>`;
    return `<p class="sc-snd">${esc(m.name || "Music")}</p>`
      + `<div class="sc-two">` + field("Starts at (seconds)", `<input type="number" id="scMusAt" min="0" max="60" step="0.1" value="${m.at}">`)
      + field("Volume", `<input type="range" id="scMusVol" min="0" max="100" step="5" value="${Math.round(100 * (m.vol ?? 0.8))}">`) + `</div>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMusHear">Hear it</button>`
      + `<button type="button" class="btn small" id="scMusPick">Change…</button>`
      + `<button type="button" class="btn small" id="scMusOff">Remove</button></div>`
      + (S.anim ? "" : `<p class="hint">It plays with the timeline: choose Timeline at the top.</p>`);
  }
  function soundHtml(a, r, dis) {
    const s = r.sound, first = esc(a.sim?.first || r.name || "this Sim");
    if (!s) return `<p class="hint">A voice, music or your own recording for ${first}, played with the timeline.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scSndPick"${dis ? " disabled" : ""}>Choose a sound…</button></div>`;
    return `<p class="sc-snd">${esc(s.name || "A sound")}</p>`
      + field("Starts at (seconds)", `<input type="number" id="scSndAt" min="0" max="60" step="0.1" value="${s.at}"${dis ? " disabled" : ""}>`)
      + (isPet(a) ? "" : `<label class="sc-check"><input type="checkbox" id="scSndLips"${s.lips ? " checked" : ""}${dis ? " disabled" : ""}> Lip sync</label>`)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scSndHear">Hear it</button>`
      + `<button type="button" class="btn small" id="scSndPick"${dis ? " disabled" : ""}>Change…</button>`
      + `<button type="button" class="btn small" id="scSndOff"${dis ? " disabled" : ""}>Remove</button></div>`
      + (S.anim ? "" : `<p class="hint">It plays with the timeline: choose Timeline at the top.</p>`);
  }
  // the sound picker: the game's sounds by set, or the player's own
  const PAGE = 40;
  async function soundDialog(i) {
    const music = i === "music", r = music ? {name: "the scene"} : simRec(i), want = store.get(music ? "scMusTab" : "scSndTab", music ? "game" : "voice");
    let sets;
    try { sets = await soundSets(); } catch (e) { return toast(`Couldn't list the game's sounds: ${lc(e.message)}. Try again.`, true); }
    const choose = async (src, name) => { closeDialog(); await setSound(i, {src, at: music ? 0 : S.time >= tl().len - 0.05 ? 0 : Math.round(S.time * 10) / 10, ...(music ? {} : {lips: !isPet(act(i))}), name: name.slice(0, 120)}); };
    dialog(music ? "Music for the scene" : `A sound for ${esc(act(i)?.sim?.first || r.name || "this Sim")}`,
      `<div class="sc-seg" role="tablist" aria-label="Where the sound comes from">${music ? "" : `<button type="button" class="chip-btn" data-snd-tab="voice" role="tab">Their voice</button>`}<button type="button" class="chip-btn" data-snd-tab="game" role="tab">The game's</button><button type="button" class="chip-btn" data-snd-tab="own" role="tab">Your own</button></div>`
      + `<div id="scSndBody"></div>`, box => {
      const body = box.querySelector("#scSndBody");
      const tab = async which => {
        store.set(music ? "scMusTab" : "scSndTab", which);
        box.querySelectorAll("[data-snd-tab]").forEach(b => { const on = b.dataset.sndTab === which; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
        if (which === "game") return gameTab();
        if (which === "voice") return voiceTab();
        body.innerHTML = `<p class="hint">Loading your sounds…</p>`;
        let own;
        try { own = await ownSounds(); } catch (e) { body.innerHTML = `<p class="err">Couldn't list your sounds: ${esc(lc(e.message))}. Try again.</p>`; return; }
        body.innerHTML = `<div class="sc-sndlist">${own.length ? own.map(x => `<div class="sc-sndrow"><button type="button" class="btn small" data-snd-hear="own:${x.id}">Play</button><span>${esc(x.name)}</span><button type="button" class="btn small primary" data-snd-use="own:${x.id}" data-snd-name="${esc(x.name)}">Use</button></div>`).join("") : `<p class="hint">None yet.</p>`}</div>`
          + `<div class="sc-tools"><button type="button" class="btn small" id="scSndFile">Add a sound file…</button><button type="button" class="btn small${SND.rec ? " on" : ""}" id="scSndMic">${SND.rec ? "Stop recording" : "Record with the microphone"}</button></div>`
          + `<input type="file" id="scSndFileIn" accept="audio/wav, audio/mpeg, audio/ogg, audio/mp4, audio/webm, .wav, .mp3, .ogg, .m4a, .webm" hidden>`
          + hintMore("WAV, MP3, OGG or M4A, about 3 MB at most.", "They're kept in the tracker's data folder, never in the game.");
        const fin = body.querySelector("#scSndFileIn");
        body.querySelector("#scSndFile").onclick = () => fin.click();
        fin.onchange = async () => { const f = fin.files[0]; fin.value = ""; if (f) await upload(f, f.name.replace(/\.[^.]+$/, "")); };
        body.querySelector("#scSndMic").onclick = e => mic(e.currentTarget);
      };
      const upload = async (blob, name) => {
        if (blob.size > 2_900_000) return toast("Couldn't add that sound: it's bigger than about 3 MB. Try a shorter one.", true);
        const data = await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the file couldn't be read")); rd.readAsDataURL(blob); }).catch(e => { toast(`Couldn't add that sound: ${lc(e.message)}. Try again.`, true); return null; });
        if (data === null) return;
        try { await api("/api/studio/mysound", {data, name}); } catch (e) { return toast(`Couldn't add that sound: ${lc(e.message)}. Try again.`, true); }
        SND.own = null; toast("Added"); tab("own");
      };
      // the microphone: up to 30 seconds, stopped by the same button
      const mic = async btn => {
        if (SND.rec) { SND.rec.keep = true; SND.rec.stop(); return; }
        if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") return toast("Couldn't record: this window can't use a microphone. Try a sound file.", true);
        let stream;
        try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); } catch { return toast("Couldn't record: the microphone wasn't allowed or isn't there. Try again.", true); }
        const chunks = [], rec = SND.rec = new MediaRecorder(stream);
        rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
        rec.onstop = () => {
          stream.getTracks().forEach(t => t.stop()); clearTimeout(rec.cut); if (SND.rec === rec) SND.rec = null;
          const now = document.querySelector("#scSndMic");   // (the button as drawn now: the tab may have been drawn again)
          if (now) { now.textContent = "Record with the microphone"; now.classList.remove("on"); }
          if (!rec.keep || !document.querySelector("#scSndBody")) return;   // (kept unless the box was closed)
          const stamp = new Date().toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
          if (chunks.length) upload(new Blob(chunks, {type: rec.mimeType || "audio/webm"}), `Recording at ${stamp}`);
        };
        rec.start(); rec.cut = setTimeout(() => { if (rec.state !== "inactive") { rec.keep = true; rec.stop(); } }, 30000);
        btn.textContent = "Stop recording"; btn.classList.add("on");
      };
      // (0.84) the game's voices by who is speaking and the mood of the line (studio/voices.py)
      const voiceTab = async (code = store.get("scVoSpk:" + (r.guid || ""), "") || speakerOf(act(i), r), moodKey = store.get("scVoMood", "talk"), page = 0) => {
        body.innerHTML = progHtml(null, "Naming the game's voices. The first time takes about half a minute");
        let got;
        try { got = await voiceLines(code); } catch (e) { got = {error: `Couldn't list the voices: ${lc(e.message).replace(/\.$/, "")}. Try again.`}; }
        if (!body.isConnected || box.querySelector("[data-snd-tab=voice]:not(.on)")) return;
        if (got.error) { body.innerHTML = `<p class="err">${esc(got.error)}</p>`; return; }
        const own = speakerOf(act(i), r), moods = got.moods || [];
        if (moodKey !== "any" && !moods.some(m => m[0] === moodKey)) moodKey = "any";
        const lines = (got.lines || []).filter(l => moodKey === "any" || l[1] === moodKey);
        const pages = Math.max(1, Math.ceil(lines.length / PAGE)), pg = Math.max(0, Math.min(pages - 1, page));
        const secs = Math.max(1, Math.min(60, +store.get("scVoSecs", 6) || 6));
        const mood = moodKey === "any" ? "any mood" : (moods.find(m => m[0] === moodKey)?.[1] || "").toLowerCase();
        body.innerHTML = hintMore(act(i)?.sim?.photo ? "Photo Sims have no voice of their own yet: choose one here." : "The game's own voice for this Sim, by mood.",
            "Adults have one of two voices, set when they're born or made. Teens, elders and children have one each; University students use the teen voice, and ghosts have their own. Each line plays one of the game's clips for it at random, as the game does.")
          + `<div class="sc-two">` + field("Voice", `<select id="scVoSpk">${VOICES.map(([c, t]) => `<option value="${c}"${c === code ? " selected" : ""}>${esc(t)}${c === own ? " (theirs)" : ""}</option>`).join("")}</select>`)
          + field("Mood", `<select id="scVoMood"><option value="any">Any mood</option>${moods.map(([k, t, n]) => `<option value="${k}"${k === moodKey ? " selected" : ""}>${esc(t)}: ${n}</option>`).join("")}</select>`) + `</div>`
          + `<div class="sc-tools">` + field("Talk for (seconds)", `<input type="number" id="scVoSecs" min="1" max="60" step="1" value="${secs}">`)
          + `<button type="button" class="btn small" id="scVoHear" title="A different run of lines each time">Play</button>`
          + `<button type="button" class="btn small primary" id="scVoUse">Use</button></div>`
          + `<h4>Lines${lines.length ? `: ${lines.length.toLocaleString("en-GB")}` : ""}</h4>`
          + `<div class="sc-sndlist" id="scVoLines">${lines.slice(pg * PAGE, pg * PAGE + PAGE).map((l, k) => { const n = pg * PAGE + k;
              return `<div class="sc-sndrow"><button type="button" class="btn small" data-vo-hear="${n}">Play</button><span>${esc(l[0])}</span><button type="button" class="btn small primary" data-vo-use="${n}">Use</button></div>`; }).join("") || `<p class="hint">None for this voice.</p>`}</div>`
          + (pages > 1 ? `<div class="sc-tools sc-sndpages"><button type="button" class="btn small" data-vo-page="${pg - 1}"${pg ? "" : " disabled"}>Earlier</button><span>${pg + 1} of ${pages}</span><button type="button" class="btn small" data-vo-page="${pg + 1}"${pg < pages - 1 ? "" : " disabled"}>Later</button></div>` : "");
        const run = () => `voice:${code}:${moodKey}:${Math.max(1, Math.min(60, Math.round(+body.querySelector("#scVoSecs").value || 6)))}:${Math.floor(Math.random() * 1e9)}`;
        const clipOf = n => { const c = lines[n][2][Math.floor(Math.random() * lines[n][2].length)]; return `game:${c[0]}:${c[1]}`; };
        body.querySelector("#scVoSpk").onchange = e => { store.set("scVoSpk:" + (r.guid || ""), e.target.value === own ? "" : e.target.value); voiceTab(e.target.value, moodKey); };
        body.querySelector("#scVoMood").onchange = e => { store.set("scVoMood", e.target.value); voiceTab(code, e.target.value); };
        body.querySelector("#scVoSecs").onchange = e => store.set("scVoSecs", Math.max(1, Math.min(60, Math.round(+e.target.value || 6))));
        body.querySelector("#scVoHear").onclick = e => hear(run(), e.currentTarget);
        body.querySelector("#scVoUse").onclick = () => { const src = run(); choose(src, `${got.name}, ${mood}, ${src.split(":")[3]} seconds`); };
        body.querySelector("#scVoLines").onclick = e => {
          const h = e.target.closest("[data-vo-hear]"), u = e.target.closest("[data-vo-use]");
          if (h) return hear(clipOf(+h.dataset.voHear), h);
          if (u) return choose(clipOf(+u.dataset.voUse), `${got.name}: ${lines[+u.dataset.voUse][0]}`);
        };
        body.querySelectorAll("[data-vo-page]").forEach(b => { b.onclick = () => voiceTab(code, moodKey, +b.dataset.voPage); });
      };
      const gameTab = () => {
        if (!sets.length) { body.innerHTML = `<p class="hint">The tracker didn't find the game's sound files.</p>`; return; }
        const pick = store.get(music ? "scMusSet" : "scSndSet", ""), cur = sets.find(x => x.key === pick) || sets.find(x => x.group === (music ? "music" : "voice")) || sets[0];
        body.innerHTML = field("Sounds", `<select id="scSndSet">${SOUND_GROUPS.map(([k, t]) => sets.some(x => x.group === k) ? `<optgroup label="${t}">${sets.filter(x => x.group === k).map(x => `<option value="${esc(x.key)}"${x === cur ? " selected" : ""}>${esc(x.label)}: ${x.count.toLocaleString("en-GB")}</option>`).join("")}</optgroup>` : "").join("")}</select>`)
          + `<div id="scSndClips" class="sc-sndlist"><p class="hint">Loading…</p></div>`
          + `<p class="hint">The game doesn't name its ${music ? "music" : "voice clips"}, so they're numbered; play a few to find one.</p>`;
        const sel = body.querySelector("#scSndSet");
        sel.onchange = () => { store.set(music ? "scMusSet" : "scSndSet", sel.value); clips(sets.find(x => x.key === sel.value), 0); };
        clips(cur, 0);
      };
      const clips = async (set, page) => {
        const el = body.querySelector("#scSndClips"); if (!el || !set) return;
        let got = set.clips;
        if (!got) {
          try { const j = await api(`/api/studio/sounds/${set.key}.json`); if (j.error) throw new Error(j.error); got = set.clips = j.clips || []; }
          catch (e) { el.innerHTML = `<p class="err">Couldn't list those sounds: ${esc(lc(e.message).replace(/\.$/, ""))}. Try again.</p>`; return; }
        }
        if (!body.querySelector("#scSndClips")) return;
        const pages = Math.max(1, Math.ceil(got.length / PAGE)), pg = Math.max(0, Math.min(pages - 1, page));
        const name = n => `${set.label}, number ${n + 1}`;
        el.innerHTML = got.slice(pg * PAGE, pg * PAGE + PAGE).map(([c], k) => { const n = pg * PAGE + k, src = `game:${set.key}:${c}`;
            return `<div class="sc-sndrow"><button type="button" class="btn small" data-snd-hear="${src}">Play</button><span>Number ${n + 1}</span><button type="button" class="btn small primary" data-snd-use="${src}" data-snd-name="${esc(name(n))}">Use</button></div>`; }).join("")
          + (pages > 1 ? `<div class="sc-tools sc-sndpages"><button type="button" class="btn small" data-snd-page="${pg - 1}"${pg ? "" : " disabled"}>Earlier</button><span>${pg + 1} of ${pages}</span>`
            + `<button type="button" class="btn small" data-snd-page="${pg + 1}"${pg < pages - 1 ? "" : " disabled"}>Later</button><button type="button" class="btn small" data-snd-page="?">Any one</button></div>` : "");
        el.onclick = e => {
          const b = e.target.closest("[data-snd-page]"); if (!b) return;
          if (b.dataset.sndPage !== "?") return clips(set, +b.dataset.sndPage);
          const n = Math.floor(Math.random() * got.length);
          clips(set, Math.floor(n / PAGE)).then(() => { const row = el.querySelectorAll(".sc-sndrow")[n % PAGE]; row?.classList.add("on"); row?.querySelector("[data-snd-hear]")?.click(); row?.scrollIntoView({block: "nearest"}); });
        };
      };
      box.addEventListener("click", e => {
        const t = e.target.closest("[data-snd-tab], [data-snd-hear], [data-snd-use]"); if (!t) return;
        if (t.dataset.sndTab) return tab(t.dataset.sndTab);
        if (t.dataset.sndHear) return hear(t.dataset.sndHear, t);
        if (t.dataset.sndUse) return choose(t.dataset.sndUse, t.dataset.sndName || "A sound");
      });

      tab(want === "own" ? "own" : want === "voice" && !music ? "voice" : "game");
    });
  }
  // (0.84) the game's speakers (studio/voices.py SPEAKERS) and the one a Sim has (speakerOf, below)
  const VOICES = [["afa", "Adult woman, voice A"], ["afb", "Adult woman, voice B"], ["ama", "Adult man, voice A"], ["amb", "Adult man, voice B"],
    ["tfa", "Teenage girl"], ["tma", "Teenage boy"], ["efa", "Elderly woman"], ["ema", "Elderly man"], ["ca", "Child"], ["p", "Toddler"], ["b", "Baby"],
    ["afg", "Ghost, adult woman"], ["amg", "Ghost, adult man"], ["tfg", "Ghost, teenage girl"], ["tmg", "Ghost, teenage boy"], ["efg", "Ghost, elderly woman"],
    ["emg", "Ghost, elderly man"], ["cg", "Ghost, child"], ["sev", "Servo the robot"], ["nda", "Large dog"], ["nla", "Small dog"], ["nka", "Cat"],
    ["ndg", "Ghost large dog"], ["nlg", "Ghost small dog"], ["nkg", "Ghost cat"], ["sk", "Skunk"]];
  // as the game builds it (voices.speaker): University students talk with the teen voice, ghosts with the ghost one,
  // and an adult's Voice Type picks A (even) or B (odd)
  function speakerOf(a, r) {
    const tail = a?.sim?.dead && r?.ghost ? "g" : "a", sp = String(a?.sim?.species || "").toLowerCase();
    if (sp) return `n${{"large dog": "d", "small dog": "l", cat: "k"}[sp] || "d"}${tail}`;
    const age = r?.age || a?.sim?.age, sex = a?.sim?.gender === "Female" ? "f" : "m";
    if (age === "Baby") return "b";
    if (age === "Toddler") return "p";
    if (age === "Child") return "c" + tail;
    if (age === "Teen" || age === "Young Adult") return `t${sex}${tail}`;
    if (age === "Elder") return `e${sex}${tail}`;
    const v = a?.sim?.voice;
    return `a${sex}${tail === "g" ? "g" : Number.isInteger(v) && v % 2 ? "b" : "a"}`;
  }
  const VOICE_LINES = new Map();
  async function voiceLines(code) {
    if (VOICE_LINES.has(code)) return VOICE_LINES.get(code);
    const got = await api(`/api/studio/voices.json?code=${encodeURIComponent(code)}`);
    if (!got.error) VOICE_LINES.set(code, got);
    return got;
  }
  // (sounds for the timeline: ready before it plays, so they start in time)
  async function soundsReady(who) {
    const want = [...new Set([...who.map(a => a.rec.sound?.src), S.scene.music?.src].filter(Boolean))], bufs = new Map();
    if (!want.length) return bufs;
    try { await audioCtx().resume?.(); } catch {}
    busy("Getting the sounds ready");
    try {
      for (const src of want) {
        try { bufs.set(src, await soundBuf(src)); }
        catch (e) { toast(`Couldn't play ${src === S.scene.music?.src ? "the scene's music" : "a Sim's sound"}: ${lc(e.message)}. Try again.`, true); }
      }
    } finally { busy(""); }
    return bufs;
  }

  // ---------------------------------------------------------------- Try on (step 12a: your mod collection, read only)
  // Every outfit and hairstyle installed for the Sim's age and sex, the game's and your Downloads folder's (custom
  // content first, with what the custom content checker found in its file); one tried on is kept with the scene.
  const WARD = {lists: new Map(), cc: null};
  const wearQuery = r => r.wear ? `${r.wear.outfit ? "&wear=" + r.wear.outfit : ""}${r.wear.hair ? "&whair=" + r.wear.hair : ""}` : "";
  // the game's part names a little plainer: "afbodydressformallong_whitewedding" -> "Dressformallong, whitewedding"
  const wearName = n => {
    const m = String(n).replace(/^casie_/, "").replace(/_clone$/, "").match(/^[a-z][mfu](?:body|top|bottom|hair)?(.*?)(?:_([a-z0-9]+))?$/);
    const stem = (m?.[1] || n).replace(/_/g, " ").trim() || n, col = m?.[2];
    return stem.charAt(0).toUpperCase() + stem.slice(1) + (col ? ", " + col : "");
  };
  async function ccFindings() {   // (the last check of this game folder's Downloads: {file: [finding...]})
    if (WARD.cc && WARD.ccHood === S.scene.hood) return WARD.cc;
    const by = {};
    WARD.ccHood = S.scene.hood;
    try {
      const got = await api(`/api/ccscan?instance=${parseInt(S.scene.hood, 10)}`);
      for (const f of got.report?.findings || []) for (const file of f.files || []) (by[String(file).replace(/\//g, "\\").toLowerCase()] ||= []).push(f);
      WARD.checked = !!got.report;
    } catch {}
    return (WARD.cc = by);
  }
  function wardrobeDialog(i) {
    const a = act(i), r = simRec(i);
    if (!a?.sim) return;
    const age = r.age || (a.sim.age === "Young Adult" ? "Adult" : a.sim.age), sex = a.sim.gender === "Male" ? "m" : "f";
    let kind = store.get("scWardKind", "outfit"), only = false, find = "";
    dialog(`Try on: ${esc(a.sim.first || r.name || "this Sim")}`,
      `<div class="sc-seg" role="tablist" aria-label="What to try on"><button type="button" class="chip-btn" data-ward-kind="outfit" role="tab">Clothes</button><button type="button" class="chip-btn" data-ward-kind="hair" role="tab">Hair</button></div>`
      + `<div class="sc-mvrow">${field("Find", `<input type="search" id="scWardFind" maxlength="60" placeholder="Part of a name">`)}</div>`
      + `<label class="sc-check"><input type="checkbox" id="scWardCC"> Only custom content</label>`
      + `<div id="scWardList" class="sc-sndlist"><p class="hint">Loading…</p></div>`
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="scWardOwn"${r.wear ? "" : " disabled"}>Their own</button></div>`
      + `<p class="hint">Custom content is from your Downloads folder; what the custom content checker found is shown beside it.</p>`, box => {
      const list = box.querySelector("#scWardList");
      const draw = async () => {
        box.querySelectorAll("[data-ward-kind]").forEach(b => { const on = b.dataset.wardKind === kind; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
        const lk = `${S.scene.hood}|${age}|${sex}|${kind}`;
        let items = WARD.lists.get(lk);
        if (!items) {
          try { const got = await api(`/api/studio/wardrobe.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(age)}&sex=${sex}&kind=${kind}`); if (got.error) throw new Error(got.error); items = got.items || []; WARD.lists.set(lk, items); }
          catch (e) { list.innerHTML = `<p class="err">Couldn't list them: ${esc(why(e))}. Try again.</p>`; return; }
        }
        const cc = await ccFindings(), f = find.toLowerCase(), cur = kind === "outfit" ? r.wear?.outfit : r.wear?.hair;
        const shown = items.filter(([, name, file]) => (!only || file) && (!f || wearName(name).toLowerCase().includes(f) || name.toLowerCase().includes(f) || file.toLowerCase().includes(f))).slice(0, 300);
        list.innerHTML = shown.length ? shown.map(([key, name, file]) => {
          const finds = file ? cc[file.toLowerCase()] || [] : [];
          const said = finds.slice(0, 2).map(x => `${x.level === "problem" ? "Problem" : "Note"}: ${esc(String(x.detail || "").slice(0, 160))}`).join("; ");
          return `<div class="sc-sndrow${key === cur ? " on" : ""}"><span title="${esc(name)}">${esc(wearName(name))}${file ? `<small class="sc-wardfile">${esc(file)}${said ? " · " + said : WARD.checked ? " · nothing found in the last check" : ""}</small>` : ""}</span>`
            + `<button type="button" class="btn small${key === cur ? "" : " primary"}" data-ward-wear="${key}" data-ward-name="${esc(name)}"${key === cur ? " disabled" : ""}>${key === cur ? "Wearing" : "Wear"}</button></div>`;
        }).join("") + (items.length > 300 && shown.length === 300 ? `<p class="hint">The first 300 shown; type part of a name to find others.</p>` : "")
          : `<p class="hint">${only ? "No custom content for this age and sex." : "Nothing matches."}</p>`;
      };
      box.addEventListener("click", async e => {
        const k = e.target.closest("[data-ward-kind]");
        if (k) { kind = k.dataset.wardKind; store.set("scWardKind", kind); return draw(); }
        const w = e.target.closest("[data-ward-wear]");
        if (w) {
          const key = w.dataset.wardWear, name = w.dataset.wardName;
          await change(["s" + i], async () => {
            const was = r.wear || {};
            r.wear = kind === "outfit" ? {...was, outfit: key, oname: name.slice(0, 120)} : {...was, hair: key, hname: name.slice(0, 120)};
            a.pending = null; await refresh();
          });
          sideAndTop(); box.querySelector("#scWardOwn").disabled = !r.wear; return draw();
        }
        if (e.target.closest("#scWardOwn")) {
          await change(["s" + i], async () => { r.wear = null; a.pending = null; await refresh(); });
          sideAndTop(); box.querySelector("#scWardOwn").disabled = true; return draw();
        }
      });
      let ft = 0;
      box.querySelector("#scWardFind").addEventListener("input", e => { find = e.target.value.trim(); clearTimeout(ft); ft = setTimeout(draw, 200); });
      box.querySelector("#scWardCC").addEventListener("change", e => { only = e.target.checked; draw(); });
      draw();
    });
  }

  // ---------------------------------------------------------------- A Sim from a photo (step 11)
  // MediaPipe's Face Landmarker finds 478 face points in the photo, in the page (the photo isn't kept or sent). The
  // same model finds them on the game's plain head, drawn here front on, which ties each point to a point of the
  // head; the tracker then fits Create-a-Sim's own sliders, within their ranges, so the head moves as the photo's face
  // differs from it. Colours are read from the photo and can be changed. Nothing is written to the game.
  const PH = {lm: null, lmP: null, pm: null, pmP: null, maps: new Map(), sims: null};
  const faceModelOnce = () => {   // (one, however many ask at once; made again if the browser took its drawing context)
    if (PH.lm?.lost()) { try { PH.lm.close(); } catch {} PH.lm = null; PH.lmP = null; }
    return (PH.lmP ||= faceModel().then(m => (PH.lm = m), e => { PH.lmP = null; throw e; }));
  };
  // (0.67, B13) the pose model that finds the people in a photo: one, kept like the face model. One made and closed
  // for each photo left its memory to the browser's tidy-up, and a long visit ran out
  const photoPoseOnce = () => {
    if (PH.pm?.lost()) { try { PH.pm.close(); } catch {} PH.pm = null; PH.pmP = null; }
    return (PH.pmP ||= poseModel("IMAGE", 6).then(m => (PH.pm = m), e => { PH.pmP = null; throw e; }));
  };
  // (0.67, B13) every MediaPipe task in the page is made here, on a small canvas of its own. MediaPipe draws each
  // picture through a WebGL context on that canvas, even on the CPU. Closing a task frees its context at once: left
  // to the browser, closed tasks' contexts piled up (findFaces made five a call), and after a few hundred the
  // browser dropped the oldest live one, the shared face model's, which then gave the first picture's face for every
  // picture. lost() says whether that has happened to a task, so a kept one can be made again.
  async function mpTask(kind, options) {
    const lib = await import("/studio/mp/vision_bundle.mjs");
    const cv = typeof OffscreenCanvas === "function" ? new OffscreenCanvas(1, 1) : document.createElement("canvas");
    let gl = null;
    const own = cv.getContext.bind(cv);
    cv.getContext = (type, ...rest) => { const c = own(type, ...rest); if (c && /webgl/.test(type)) gl = c; return c; };   // (MediaPipe's own context, never one made here)
    const t = await lib[kind].createFromOptions({wasmLoaderPath: "/studio/mp/vision_wasm_internal.js", wasmBinaryPath: "/studio/mp/vision_wasm_internal.wasm"},
      {...options, canvas: cv});
    const close = t.close.bind(t);
    t.close = () => { try { close(); } finally { try { gl?.getExtension("WEBGL_lose_context")?.loseContext(); } catch {} gl = null; } };
    t.lost = () => !!gl?.isContextLost();
    return t;
  }
  function faceModelClose() {
    try { PH.lm?.close(); } catch {} PH.lm = null; PH.lmP = null;
    try { PH.pm?.close(); } catch {} PH.pm = null; PH.pmP = null;
    const sp = segP; segP = null; segM = null; sp?.then(m => { try { m.close(); } catch {} }, () => {});   // (0.48: the hair segmenter too)
    const fp = PH.fmP; PH.fmP = null; fp?.then(m => { try { m.close(); } catch {} }, () => {});   // (0.72c: and the photo's face shapes model)
  }
  // (0.67) MediaPipe's lip points and the chin and jaw points below them: what a smile or an open mouth moves
  const MOUTH_POINTS = [0, 13, 14, 17, 37, 39, 40, 61, 78, 80, 81, 82, 84, 87, 88, 91, 95, 146, 178, 181, 185, 191, 267, 269, 270, 291, 308, 310,
                        311, 312, 314, 317, 318, 321, 324, 375, 402, 405, 409, 415, 18, 83, 313, 200, 199, 175, 152, 148, 176, 149, 377, 400, 378,
                        57, 287, 43, 273, 106, 335, 182, 406, 204, 424, 211, 431, 32, 262, 194, 418, 201, 421];
  const TONES = [[1, "Light"], [2, "Medium"], [3, "Tan"], [4, "Dark"]];
  // (0.70, B7) the game's make-up a photo Sim can wear (makeup.json, tools/make_makeup_table.py), loaded once
  const MAKEUP_KINDS = [["lipstick", "Lipstick"], ["eyeshadow", "Eyeshadow"], ["eyeliner", "Eyeliner"], ["blush", "Blush"]];
  let MAKEUP = null, MAKEUP_P = null, BEARD_SEEN = null;
  // (0.70c, B8) the game's glasses and jewellery (studio/accessories.json: per menu, each look and the game's items
  // for it at each life stage and sex, "3f"); off until the player ticks Glasses and jewellery
  let ACC = null, ACC_P = null;
  const ACC_MENUS = [["glasses", "Glasses"], ["earrings", "Earrings"], ["nose", "Nose"]];
  const accTable = () => ACC_P ||= fetch("/studio/accessories.json").then(r => r.ok ? r.json() : null).then(t => (ACC = t?.looks || null), () => { ACC_P = null; return null; });
  // What the photo shows, from the segmenter's "other" class round the eyes and across the nose's bridge (glassesReading):
  // on 168 hand-labelled photos it found 55 of 56 with glasses and none of 112 without; sunglasses cover most of the
  // eyes. The suggestion is a plain style the game has at every age, since the reading can't tell frames apart.
  const PHOTO_GLASSES_SUGGEST = true;
  const GLASSES_LOOK = {glasses: "eyeglassesthinrims", sun: "sunglasseship"};
  const glassesKind = r => !r || r.segEyes == null ? null : (r.segEyes > 0.05 || r.segBridge > 0.02) ? (r.segEyes > 0.55 ? "sun" : "glasses") : null;
  async function glassesFrom(src, L) {
    if (!(PH.glassesSuggest ?? PHOTO_GLASSES_SUGGEST)) return null;
    const cv = document.createElement("canvas"); cv.width = src.width; cv.height = src.height; cv.getContext("2d").drawImage(src, 0, 0);
    const seg = await segModel(), mk = seg.segment(cv).categoryMask;
    try { return glassesKind(glassesReading(cv, L, {cls: mk.getAsUint8Array().slice(), MW: mk.width, MH: mk.height})); } finally { mk.close?.(); }
  }
  const makeupTable = () => MAKEUP_P ||= fetch("/studio/makeup.json").then(r => r.ok ? r.json() : null).then(t => { BEARD_SEEN = t?.beards || null; return (MAKEUP = t?.kinds || null); }, () => { MAKEUP_P = null; return null; });
  // (Phase 2, 2.1) Custom skins, eye and hair colours and make-up (Downloads and Studio's own made items) a photo Sim
  // can wear, for one neighbourhood's game, age and sex (studio_server.photo_custom_items): asked once each
  const CUSTOM = new Map();
  const packBits = a => { const b = new Uint8Array(a.length >> 3); for (let i = 0; i < a.length; i++) if (a[i]) b[i >> 3] |= 1 << (i & 7); let t = ""; for (const x of b) t += String.fromCharCode(x); return btoa(t); };
  const photoLookOf = (ph, sp) => {   // (13 Dec 2026: what the photos showed; see studio_server._photo_look)
    const l = ph.look ? {...ph.look} : sp?.look ? {...sp.look} : null;
    if (!l) return {};
    if (ph.lookHair?.length) l.hair = ph.lookHair.slice(0, 6);
    if (l.skin && !Object.keys(l.skin).length) delete l.skin;
    return Object.keys(l).length > 1 ? {look: l} : {};
  };
  const photoCodesOf = (ph, sp) => { const c = ph.codes || sp.codes, o = {}; for (const k of ["skin", "eye", "hair"]) if (/^#[0-9a-f]{6}$/.test(c?.[k] || "")) o[k] = c[k]; return Object.keys(o).length ? {codes: o} : {}; };
  const photoCustomOf = sp => ({...(sp.skin ? {skin: sp.skin} : {}), ...(sp.eyeg ? {eyeg: sp.eyeg} : {}), ...(sp.hairg ? {hairg: sp.hairg} : {}), ...(Object.keys(sp.cmk || {}).length ? {cmk: sp.cmk} : {})});
  const customTable = (sex, age = "Adult") => {
    const k = `${S.scene?.hood || ""}|${sex}|${age}`;
    if (!CUSTOM.has(k)) CUSTOM.set(k, api(`/api/studio/photo/custom.json?hood=${encodeURIComponent(S.scene?.hood || "")}&sex=${sex}&age=${encodeURIComponent(age)}`)
      .then(t => (t && !t.error ? t : null), () => null).then(t => { if (!t) CUSTOM.delete(k); return t; }));
    return CUSTOM.get(k);
  };
  const customNow = (sex, age = "Adult") => { const p = CUSTOM.get(`${S.scene?.hood || ""}|${sex}|${age}`); return p?.done || null; };
  const customLoad = async (sex, age) => { const p = customTable(sex, age), t = await p; p.done = t; return t; };
  // (Phase 2) the custom colour nearest the photo's, set against the game's own drawn colours: a custom item's texture
  // colour less the texture colour of the game value nearest it, added to that value's drawn colour, so both are read
  // the same way; taken only when clearly nearer (three quarters of the game's distance)
  const PHOTO_CUSTOM_COLOURS = true;
  // (13 Dec 2026, measured on Google's Monk Skin Tone photos) no custom skin when the face reads darker than this L*: no
  // well-lit face there read under 33, even the darkest skin, so a darker reading is a dim photo, not dark skin (a
  // custom skin darker than the game's darkest was suggested 20 times, 19 of them in dim photos, 12 for lighter skin)
  const CUSTOM_SKIN_MIN_L = 30;
  const skinLitEnough = lab => !!lab && lab[0] >= (PH.customSkinMinL ?? CUSTOM_SKIN_MIN_L);
  function customColour(lab, items, gameRaw, drawn, field, chosen) {
    if (!lab || !items?.length || !gameRaw || !drawn?.[chosen]) return null;
    const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
    let best = null, bd = d(lab, drawn[chosen]) * 0.75;
    for (const it of items) {
      const g = gameRaw[it[field]], dr = drawn[it[field]];
      if (!g || !dr) continue;
      const a = toLab(it.rgb.map(v => v / 255)), b = toLab(g.map(v => v / 255)), est = dr.map((v, i) => v + a[i] - b[i]), x = d(lab, est);
      if (x < bd) { bd = x; best = it; }
    }
    return best;
  }
  const EYES = [["dkbrown", "Dark brown"], ["dkblue", "Dark blue"], ["ltblue", "Light blue"], ["green", "Green"], ["gray", "Grey"]];
  const HAIRS = [["black", "Black"], ["brown", "Brown"], ["blond", "Blond"], ["red", "Red"]];
  const BROWS = [["combed", "Combed"], ["bushy", "Bushy"], ["tweased", "Thin"]];
  const BEARDS = [["", "None"], ["uuface-stubble1", "Stubble, light"], ["uuface-stubble2", "Stubble"], ["uuface-stubble3", "Stubble, heavy"],
                  ["uuface-stubble4", "Stubble, full"], ["uuface-beard", "Beard"], ["uuface-goatee", "Goatee"], ["uuface-mustache", "Moustache"]];
  const SLIDER_GROUPS = [["head", "Head", /^(face|forehead|cheeks|chkbones)/], ["brow", "Brows", /^brow/], ["eyes", "Eyes", /^eye/], ["nose", "Nose", /^nose/],
                         ["mouth", "Mouth", /^(mouth|lip)/], ["jaw", "Jaw and chin", /^(jaw|chin)/], ["ears", "Ears", /^ears/]];
  const SLIDER_WORDS = ["chkbones", "forehead", "nostrils", "rosebud", "concave", "convex", "straight", "corners", "eyelash", "bridge", "square", "orbit", "squint",
    "cheeks", "broad", "taper", "flare", "point", "angle", "shape", "scale", "thick", "width", "mouth", "narr", "moon", "wide", "weak", "strong", "brow", "arch", "back",
    "fwd", "roll", "down", "chin", "ears", "only", "eyes", "face", "short", "long", "small", "nose", "thin", "flat", "turn", "jaw", "lip", "big", "fat", "out", "tip",
    "rot", "in", "up", "z", "y", "l", "u"];
  const WORD_SAY = {chkbones: "cheekbones", fwd: "forward", narr: "narrow", z: "depth", y: "height", l: "lower", u: "upper", rot: "turn", rosebud: "rosebud"};
  function sliderLabel(name) {
    let s = name.replace(/^uumod/, ""), out = [];
    while (s) {
      const w = SLIDER_WORDS.find(x => s.startsWith(x));
      if (!w) { out.push(s); break; }
      out.push(WORD_SAY[w] || w); s = s.slice(w.length);
    }
    const t = out.join(" ");
    return t.charAt(0).toUpperCase() + t.slice(1);
  }
  async function faceModel() {
    return mpTask("FaceLandmarker", {baseOptions: {modelAssetPath: "/studio/mp/face_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numFaces: 5, minFaceDetectionConfidence: 0.4});
  }
  // (0.19) every face in a photo, as [{L: 478 points in the whole photo's terms, box}], the biggest first. The face model
  // only finds faces that fill a good part of the picture, so the pose model finds the people first and each head is
  // looked at again, close (a square of about twice the head, drawn bigger)
  async function findFaces(src) {
    const fl = await faceModelOnce(), W = src.width, H = src.height, out = [];
    const add = (L, mx, my, mw, mh) => {
      const pts = L.map(p => ({x: mx + p.x * mw, y: my + p.y * mh, z: p.z * mw}));
      const xs = pts.slice(0, 468).map(p => p.x), ys = pts.slice(0, 468).map(p => p.y), box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      const c = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2];
      if (out.some(o => Math.abs((o.box[0] + o.box[2]) / 2 - c[0]) < (o.box[2] - o.box[0]) / 2 && Math.abs((o.box[1] + o.box[3]) / 2 - c[1]) < (o.box[3] - o.box[1]) / 2)) return;
      out.push({L: pts, box});
    };
    for (const L of fl.detect(src).faceLandmarks || []) add(L, 0, 0, 1, 1);
    let pm = null;
    try {
      pm = await photoPoseOnce();
      const crop = document.createElement("canvas"); crop.width = crop.height = 512;
      const g = crop.getContext("2d");
      for (const P of pm.detect(src).landmarks || []) {
        const head = P.slice(0, 11), xs = head.map(p => p.x * W), ys = head.map(p => p.y * H);
        const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 8), side = span * 2.6;
        const cx = (Math.max(...xs) + Math.min(...xs)) / 2, cy = (Math.max(...ys) + Math.min(...ys)) / 2, x0 = cx - side / 2, y0 = cy - side / 2;
        g.fillStyle = "#000"; g.fillRect(0, 0, 512, 512);
        g.drawImage(src, x0, y0, side, side, 0, 0, 512, 512);
        const got = fl.detect(crop).faceLandmarks || [];
        for (const L of got.slice(0, 1)) add(L, x0 / W, y0 / H, side / W, side / H);
      }
    } catch (e) { console.warn("pose model:", e); }
    if (PH.refine) {   // (0.67a, measured before it's kept) each face looked at again on a square round it, enlarged: a small face in a big photo gets the model's full size
      const crop = document.createElement("canvas"); crop.width = crop.height = 512;
      const g = crop.getContext("2d");
      for (const o of out) {
        const bw = (o.box[2] - o.box[0]) * W, bh = (o.box[3] - o.box[1]) * H, side = 1.8 * Math.max(bw, bh, 8);
        const x0 = (o.box[0] + o.box[2]) / 2 * W - side / 2, y0 = (o.box[1] + o.box[3]) / 2 * H - side / 2;
        g.fillStyle = "#000"; g.fillRect(0, 0, 512, 512); g.drawImage(src, x0, y0, side, side, 0, 0, 512, 512);
        const L = (fl.detect(crop).faceLandmarks || [])[0];
        if (!L) continue;
        const pts = L.map(p => ({x: x0 / W + p.x * side / W, y: y0 / H + p.y * side / H, z: p.z * side / W}));
        if (Math.hypot((pts[1].x - o.L[1].x) * W, (pts[1].y - o.L[1].y) * H) > 0.15 * side) continue;   // (another face: kept as it was)
        const xs = pts.slice(0, 468).map(p => p.x), ys = pts.slice(0, 468).map(p => p.y);
        o.L = pts; o.box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      }
    }
    return out.sort((a, b) => (b.box[2] - b.box[0]) * (b.box[3] - b.box[1]) - (a.box[2] - a.box[0]) * (a.box[3] - a.box[1]));
  }
  const why = (e, dflt = "the tracker didn't answer") => lc(String(e?.message || dflt)).replace(/[.?!]+$/, "");   // (a reason after "Couldn't X: ")
  const b64 = (s, T) => { const b = Uint8Array.from(atob(s), c => c.charCodeAt(0)); return new T(b.buffer, 0, b.byteLength / T.BYTES_PER_ELEMENT); };
  // a head drawn front on in software (no 3D context): its own axes, x across, y to the front, z up; each point's
  // place in the picture, and whether it can be seen
  // (0.62) opts.turn [yaw, pitch] (radians): the head (and hair) turned round its middle first, to match a photo's angle
  function turnedCopy(arr, turn, c, normals = false) {
    if (!arr || !turn) return arr;
    const [yw, pt] = turn, cy = Math.cos(yw), sy = Math.sin(yw), cp = Math.cos(pt), sp = Math.sin(pt), out = new Float32Array(arr.length);
    for (let k = 0; k < arr.length; k += 3) {
      const x = arr[k] - (normals ? 0 : c[0]), y = arr[k + 1] - (normals ? 0 : c[1]), z = arr[k + 2] - (normals ? 0 : c[2]);
      const x1 = x * cy - y * sy, y1 = x * sy + y * cy, y2 = y1 * cp - z * sp, z2 = y1 * sp + z * cp;
      out[k] = x1 + (normals ? 0 : c[0]); out[k + 1] = y2 + (normals ? 0 : c[1]); out[k + 2] = z2 + (normals ? 0 : c[2]);
    }
    return out;
  }
  // (0.67, B1) a face's points wearing an expression ({blend shape: weight}, the game's own faceblends and teeth, signed,
  // never clamped: the tracker's express() does the same), from the face's own blend shapes; P as it is without them
  function withExpression(f, P, expr) {
    if (!expr || !f.morph) return P;
    const m = f.morph, idx = Uint8Array.from(atob(m.idx), ch => ch.charCodeAt(0)), d = b64(m.d, Float32Array);
    const w = m.names.map((nm, k) => /^(faceblends|topteethblends|botteethblends)$/.test(m.groups?.[k] || "faceblends") ? expr[nm] || 0 : 0);
    if (!w.some(Boolean)) return P;
    const out = P.slice();
    for (let v = 0; v < out.length / 3; v++) for (let s2 = 0; s2 < 4; s2++) {
      const k = w[idx[4 * v + s2]];
      if (k) for (let c = 0; c < 3; c++) out[3 * v + c] += k * d[12 * v + 3 * s2 + c];
    }
    return out;
  }
  async function drawHead(entry, size, opts = {}) {
    const f = entry.face, P0 = withExpression(f, b64(f.pos, Float32Array), opts.expr), U = b64(f.uv, Float32Array), T = b64(f.tri, f.tri32 ? Uint32Array : Uint16Array), N0 = f.nor ? b64(f.nor, Float32Array) : null, n = f.n;
    let mid = null;
    if (opts.turn) { mid = [0, 0, 0]; for (let v = 0; v < n; v++) for (let i = 0; i < 3; i++) mid[i] += P0[3 * v + i] / n; }
    const P = turnedCopy(P0, opts.turn, mid), N = turnedCopy(N0, opts.turn, mid, true);
    const imgs = await Promise.all([].concat(entry.tex || []).map(f3dTex)), tex = imgs[0] ? f3dLayers(imgs) : null;   // (one texture's name, or a list of layers)
    const flip = opts.back ? -1 : 1;
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (let v = 0; v < n; v++) { x0 = Math.min(x0, P[3 * v]); x1 = Math.max(x1, P[3 * v]); y0 = Math.min(y0, P[3 * v + 2]); y1 = Math.max(y1, P[3 * v + 2]); }
    const S = size * (opts.frame || 0.82) / Math.max(x1 - x0, y1 - y0), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2 + (opts.rise || 0) * (y1 - y0);   // (B: frame and rise, a wider picture with room for hair above)
    const sx = new Float32Array(n), sy = new Float32Array(n), sz = new Float32Array(n);
    for (let v = 0; v < n; v++) { sx[v] = size / 2 + flip * (P[3 * v] - cx) * S; sy[v] = size / 2 - (P[3 * v + 2] - cy) * S; sz[v] = flip * P[3 * v + 1]; }
    const cv = document.createElement("canvas"); cv.width = cv.height = size;
    const g = cv.getContext("2d"), im = g.createImageData(size, size), D = im.data, zb = new Float32Array(size * size).fill(-1e9);
    const back = opts.bg || [150, 150, 150];   // (the hair exam's own backdrop: grey hair is lost on grey)
    for (let k = 0; k < D.length; k += 4) { D[k] = back[0]; D[k + 1] = back[1]; D[k + 2] = back[2]; D[k + 3] = 255; }
    for (let t = 0; t < T.length; t += 3) {
      const a = T[t], b = T[t + 1], c = T[t + 2];
      const ax = sx[a], ay = sy[a], bx = sx[b], by = sy[b], qx = sx[c], qy = sy[c];
      const area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax);
      if (Math.abs(area) < 1e-6) continue;
      const lx = Math.max(0, Math.floor(Math.min(ax, bx, qx))), hx = Math.min(size - 1, Math.ceil(Math.max(ax, bx, qx)));
      const ly = Math.max(0, Math.floor(Math.min(ay, by, qy))), hy = Math.min(size - 1, Math.ceil(Math.max(ay, by, qy)));
      for (let y = ly; y <= hy; y++) for (let x = lx; x <= hx; x++) {
        const px = x + 0.5, py = y + 0.5;
        const w0 = ((bx - px) * (qy - py) - (by - py) * (qx - px)) / area, w1 = ((qx - px) * (ay - py) - (qy - py) * (ax - px)) / area, w2 = 1 - w0 - w1;
        if (w0 < 0 || w1 < 0 || w2 < 0) continue;
        const z = w0 * sz[a] + w1 * sz[b] + w2 * sz[c], o = y * size + x;
        if (z <= zb[o]) continue;
        zb[o] = z;
        let r = 200, gg = 170, bb = 150;
        if (tex) {
          const u = w0 * U[2 * a] + w1 * U[2 * b] + w2 * U[2 * c], vv = w0 * U[2 * a + 1] + w1 * U[2 * b + 1] + w2 * U[2 * c + 1];
          const tx = Math.max(0, Math.min(tex.w - 1, Math.floor(u * tex.w))), ty = Math.max(0, Math.min(tex.h - 1, Math.floor((opts.vflip ? 1 - vv : vv) * tex.h))), ti = 4 * (ty * tex.w + tx);
          r = tex.rgba[ti]; gg = tex.rgba[ti + 1]; bb = tex.rgba[ti + 2];
        }
        if (opts.light && N) {   // (Phase 4b: lit as a photo is, from opts.light's side, in its colours)
          const Lt = opts.light, nx = w0 * N[3 * a] + w1 * N[3 * b] + w2 * N[3 * c], ny = flip * (w0 * N[3 * a + 1] + w1 * N[3 * b + 1] + w2 * N[3 * c + 1]), nz = w0 * N[3 * a + 2] + w1 * N[3 * b + 2] + w2 * N[3 * c + 2];
          const nl = Math.hypot(nx, ny, nz) || 1, d = Math.max(0, (flip * nx * Lt.dir[0] + ny * Lt.dir[1] + nz * Lt.dir[2]) / nl);
          D[4 * o] = r * (Lt.amb[0] + Lt.key[0] * d); D[4 * o + 1] = gg * (Lt.amb[1] + Lt.key[1] * d); D[4 * o + 2] = bb * (Lt.amb[2] + Lt.key[2] * d);
          continue;
        }
        const lit = N ? 0.55 + 0.45 * Math.max(0, flip * (w0 * N[3 * a + 1] + w1 * N[3 * b + 1] + w2 * N[3 * c + 1])) : 1;
        D[4 * o] = r * lit; D[4 * o + 1] = gg * lit; D[4 * o + 2] = bb * lit;
      }
    }
    if (opts.hair && entry.hair?.mesh) {   // (0.48: the hair over the head, its see-through parts left out)
      for (const hp of [{mesh: entry.hair.mesh, tex: entry.hair.tex}, ...(entry.hair.more || [])]) {
        const m = hp.mesh, HP = turnedCopy(b64(m.pos, Float32Array), opts.turn, mid), HU = b64(m.uv, Float32Array), HT = b64(m.tri, m.tri32 ? Uint32Array : Uint16Array), HN = m.nor ? turnedCopy(b64(m.nor, Float32Array), opts.turn, mid, true) : null;
        const ids = (Array.isArray(hp.tex) ? hp.tex : [hp.tex]).filter(Boolean), ims = (await Promise.all(ids.map(f3dTex))).filter(Boolean);
        const ht = ims.length ? (ims.length > 1 ? f3dLayers(ims) : ims[ims.length - 1]) : null;
        const hx = v => size / 2 + flip * (HP[3 * v] - cx) * S, hy = v => size / 2 - (HP[3 * v + 2] - cy) * S, hz = v => flip * HP[3 * v + 1];
        for (let t = 0; t < HT.length; t += 3) {
          const a = HT[t], b = HT[t + 1], c = HT[t + 2], ax = hx(a), ay = hy(a), bx = hx(b), by = hy(b), qx = hx(c), qy = hy(c);
          const area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax);
          if (Math.abs(area) < 1e-6) continue;
          const za = hz(a), zb2 = hz(b), zc = hz(c);
          const lx = Math.max(0, Math.floor(Math.min(ax, bx, qx))), mx = Math.min(size - 1, Math.ceil(Math.max(ax, bx, qx)));
          const ly = Math.max(0, Math.floor(Math.min(ay, by, qy))), my = Math.min(size - 1, Math.ceil(Math.max(ay, by, qy)));
          for (let y = ly; y <= my; y++) for (let x = lx; x <= mx; x++) {
            const px = x + 0.5, py = y + 0.5;
            const w0 = ((bx - px) * (qy - py) - (by - py) * (qx - px)) / area, w1 = ((qx - px) * (ay - py) - (qy - py) * (ax - px)) / area, w2 = 1 - w0 - w1;
            if (w0 < 0 || w1 < 0 || w2 < 0) continue;
            const z = w0 * za + w1 * zb2 + w2 * zc, o = y * size + x;
            if (z <= zb[o] - 0.002) continue;
            let r = 90, gg = 60, bb = 40;
            if (ht) {
              const u = w0 * HU[2 * a] + w1 * HU[2 * b] + w2 * HU[2 * c], vv = w0 * HU[2 * a + 1] + w1 * HU[2 * b + 1] + w2 * HU[2 * c + 1];
              const tx = Math.max(0, Math.min(ht.w - 1, Math.floor(u * ht.w))), ty = Math.max(0, Math.min(ht.h - 1, Math.floor((opts.vflip ? 1 - vv : vv) * ht.h))), ti = 4 * (ty * ht.w + tx);
              if (hp.acc && ht.rgba[ti + 3] < 250) {   // (0.70c: a lens, laid over what's behind it, as see-through as the game's)
                const al = ht.rgba[ti + 3] / 255, lt = HN ? 0.55 + 0.45 * Math.max(0, flip * (w0 * HN[3 * a + 1] + w1 * HN[3 * b + 1] + w2 * HN[3 * c + 1])) : 1;
                for (let i = 0; i < 3; i++) D[4 * o + i] = D[4 * o + i] * (1 - al) + ht.rgba[ti + i] * lt * al;
                continue;
              }
              if (ht.rgba[ti + 3] < 128) continue;
              r = ht.rgba[ti]; gg = ht.rgba[ti + 1]; bb = ht.rgba[ti + 2];
            }
            zb[o] = z;
            const lit = HN ? 0.55 + 0.45 * Math.max(0, flip * (w0 * HN[3 * a + 1] + w1 * HN[3 * b + 1] + w2 * HN[3 * c + 1])) : 1;
            D[4 * o] = r * lit; D[4 * o + 1] = gg * lit; D[4 * o + 2] = bb * lit;
          }
        }
      }
    }
    g.putImageData(im, 0, 0);
    // (0.72c) The picture is the Sim's mirror image: the face's -x, the Sim's own left, is on the picture's left. The
    // fit's face points are all read from it that way round, which the face sliders can't tell apart (they move both
    // sides alike), so it stays. opts.asSeen turns it round to what a camera in front would see, for every picture
    // that stands for a photo or is shown to the player.
    const out = opts.asSeen ? asSeen(cv) : cv;
    const seen = new Uint8Array(n);
    for (let v = 0; v < n; v++) {
      const x = Math.round(sx[v] - 0.5), y = Math.round(sy[v] - 0.5);
      if (x >= 0 && y >= 0 && x < size && y < size && sz[v] >= zb[y * size + x] - 0.004) seen[v] = 1;
    }
    return {cv: out, sx, sy, sz, seen, S, flip, n, cx, cy, mid};   // (sx, sy: drawHead's own way round, as the fit reads it)
  }
  // a picture turned left to right, and face points (0-1) with it (their order kept: faceFeatures sorts by place)
  function asSeen(cv) {
    const c = document.createElement("canvas"); c.width = cv.width; c.height = cv.height;
    const g = c.getContext("2d"); g.translate(c.width, 0); g.scale(-1, 1); g.drawImage(cv, 0, 0);
    return c;
  }
  const asSeenPts = L => L && L.map(p => ({...p, x: 1 - p.x}));
  const PH_SIZE = 512;
  // ---- (0.48) the closest hairstyles to a photo. MediaPipe's multiclass selfie segmenter (Apache 2.0, vendored and
  // pinned as the other models) finds the photo's hair; the photo is laid on the game's plain head by the face points
  // (a turn, size and shift, least squares) and the hair read into a 64 x 64 grid over the head's picture; each
  // hairstyle's outline on the same head comes from the tracker (hair_outlines). Scored by overlap (cells inside the
  // photo only, so hair cut off by its edge doesn't count against a long style). Ours, a guide: the player chooses.
  const HAIR_GRID = 64;
  const HAIR_GREY = true, HAIR_GREY_LIGHT = 90, HAIR_GREY_SAT = 0.16;   // (B: short grey crops found; adopted on the hairstyle exam, STAGE_LEDGER "3D plan B")
  let segP = null;
  let segM = null;
  const segModel = () => {
    if (segM?.lost()) { try { segM.close(); } catch {} segM = null; segP = null; }   // (made again if the browser took its context: mpTask)
    return (segP ||= mpTask("ImageSegmenter", {baseOptions: {modelAssetPath: "/studio/mp/selfie_multiclass_256x256.tflite", delegate: "CPU"}, runningMode: "IMAGE",
                                               outputCategoryMask: true, outputConfidenceMasks: false})
      .then(m => (segM = m), e => { segP = null; throw e; }));
  };
  // photo points P onto picture points R: [c, s, tx, ty] with R = [[c, -s], [s, c]] P + t
  function laySimilar(P, R) {
    const n = P.length, mp = [0, 1].map(i => P.reduce((t, p) => t + p[i], 0) / n), mr = [0, 1].map(i => R.reduce((t, p) => t + p[i], 0) / n);
    let a = 0, b = 0, d = 0;
    for (let k = 0; k < n; k++) { const px = P[k][0] - mp[0], py = P[k][1] - mp[1], rx = R[k][0] - mr[0], ry = R[k][1] - mr[1]; a += px * rx + py * ry; b += px * ry - py * rx; d += px * px + py * py; }
    const c = d ? a / d : 1, s = d ? b / d : 0;
    return [c, s, mr[0] - (c * mp[0] - s * mp[1]), mr[1] - (s * mp[0] + c * mp[1])];
  }
  // ---- (0.62) a face recogniser in the page: OpenCV zoo's SFace (8-bit, Apache 2.0) run by ONNX Runtime Web (MIT), both
  // vendored in vendor/onnx and served from /studio/mp/ like MediaPipe's. How alike two faces look, as a number: the
  // cosine of their 128 features (OpenCV calls 0.36 and above the same person). Each face is laid on SFace's own
  // 112-pixel template by its eyes, nose tip and mouth corners (MediaPipe's points, as OpenCV lays YuNet's), RGB 0-255.
  let sfP = null;
  const sfaceModel = () => (sfP ||= (async () => {
    const ort = await import("/studio/mp/ort.wasm.min.mjs");
    ort.env.wasm.numThreads = 1; ort.env.wasm.proxy = false;   // (no workers: the page's policy allows none)
    ort.env.wasm.wasmPaths = {mjs: "/studio/mp/ort-wasm-simd-threaded.mjs", wasm: "/studio/mp/ort-wasm-simd-threaded.wasm"};
    const r = await fetch("/studio/mp/face_recognition_sface_2021dec_int8.onnx");
    if (!r.ok) throw new Error("the face recogniser's files are missing or changed");
    const session = await ort.InferenceSession.create(new Uint8Array(await r.arrayBuffer()), {executionProviders: ["wasm"]});
    return {ort, session};
  })().catch(e => { sfP = null; throw e; }));
  // (13 Dec 2026) Sex guessed from a photo: a straight-line rule on SFace's 128 features (SEX_W, the last number the
  // offset; the features made unit length first), fitted on 600 FairFace photos (CC BY 4.0, Karkkainen and Joo 2021) and
  // tested on 539 others: right 81% of the time on every photo, 99% (80 of 81) when 90% sure, which it is for 1 photo
  // in 7, much the same for every ethnic group. Only said when that sure (SEX_SURE either way).
  const SEX_W = [-0.157,-1.453,0.892,0.105,0.466,-0.924,2.48,0.481,-0.617,0.741,1.596,-0.705,-1.789,-0.529,-1.364,1.217,0.399,-0.655,0.551,0.102,-0.601,1.305,0.563,2.584,0.759,-2.208,0.98,-0.77,1.122,-1.608,0.226,-0.285,0.845,1.479,1.363,-2.027,-1.845,-0.371,-2.928,-1.08,-2.046,-1.0,0.294,0.363,-0.025,-1.3,-0.201,-0.608,0.618,-2.128,0.538,0.287,-0.466,1.163,-1.007,-0.745,-0.65,-0.421,1.136,-1.11,-1.381,-1.514,1.667,3.216,-0.975,-1.537,-0.466,-0.145,0.406,1.076,-0.724,1.424,1.64,1.077,-0.276,1.997,-0.738,1.799,-1.707,0.081,-1.176,-0.868,0.507,1.077,-0.558,-0.781,-0.102,0.62,0.145,0.681,0.124,0.653,0.191,-3.432,0.887,-1.249,1.959,-1.706,0.687,2.625,4.126,-0.493,-1.583,1.011,-0.05,0.716,1.376,-0.336,0.028,-0.275,0.489,1.89,0.312,-1.446,1.399,-0.772,-0.498,0.434,0.184,-0.298,0.675,1.506,-2.013,-1.512,-1.337,0.748,-1.158,0.985,0.941], SEX_SURE = 0.9;
  async function guessSex(src, L) {
    const w = PH.sexW ?? SEX_W;
    if (!w || !(PH.sexGuess ?? true)) return null;
    const f = await faceFeatures(src, L);
    if (!f) return null;
    let z = w[128], len = 0;
    for (let i = 0; i < 128; i++) len += f[i] * f[i];
    len = Math.sqrt(len) || 1;   // (the features made unit length first, as the rule was fitted)
    for (let i = 0; i < 128; i++) z += w[i] * f[i] / len;
    const p = 1 / (1 + Math.exp(-z));   // (the chance they're male)
    const sure = PH.sexSure ?? SEX_SURE;
    return p >= sure ? {sex: "m", p} : p <= 1 - sure ? {sex: "f", p} : null;
  }
  const LIKENESS_TRIES = 120;   // (0.63: CMA-ES at 120 tries, about half a minute; see closer)
  const SFACE_AT = [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]];
  // the features of the face with MediaPipe points L (0-1) on picture src (a canvas), or null
  // opts (0.62, each measured on its own): grey (colour taken out, so the game's skin textures count less), oval (only
  // inside the face's outline, so hair and background don't count), aug (the mean over the face mirrored and taken a
  // little closer and further, so small differences in framing count less)
  const FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109];
  async function faceFeatures(src, L, opts = {}) {
    if (!L || L.length < 474) return null;
    const {ort, session} = await sfaceModel(), W = src.width, H = src.height, pt = k => [L[k].x * W, L[k].y * H];
    let e1 = pt(468), e2 = pt(473), m1 = pt(61), m2 = pt(291);
    if (e1[0] > e2[0]) [e1, e2] = [e2, e1];
    if (m1[0] > m2[0]) [m1, m2] = [m2, m1];
    const [c, s2, tx, ty] = laySimilar([e1, e2, pt(1), m1, m2], SFACE_AT);
    const sum = new Float32Array(128);
    for (const [k, mirror] of opts.aug ? [[1, false], [1, true], [0.94, false], [1.06, false]] : [[1, false]]) {
      const cv = document.createElement("canvas");
      cv.width = cv.height = 112;
      const g = cv.getContext("2d", {willReadFrequently: true});
      g.fillStyle = "rgb(128,128,128)"; g.fillRect(0, 0, 112, 112);
      // (about the template's middle: mirrored, then a little closer or further)
      g.setTransform(1, 0, 0, 1, 56, 56); g.scale(mirror ? -k : k, k); g.translate(-56, -56); g.transform(c, s2, -s2, c, tx, ty);
      if (opts.oval) { g.beginPath(); FACE_OVAL.forEach((i, j) => { const q = pt(i); j ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1]); }); g.closePath(); g.clip(); }
      g.drawImage(src, 0, 0); g.setTransform(1, 0, 0, 1, 0, 0);
      const d = g.getImageData(0, 0, 112, 112).data, x = new Float32Array(3 * 112 * 112);
      for (let q = 0; q < 112 * 112; q++) {
        let r = d[4 * q], gg = d[4 * q + 1], b = d[4 * q + 2];
        if (opts.grey) r = gg = b = 0.299 * r + 0.587 * gg + 0.114 * b;
        x[q] = r; x[112 * 112 + q] = gg; x[2 * 112 * 112 + q] = b;
      }
      const out = await session.run({[session.inputNames[0]]: new ort.Tensor("float32", x, [1, 3, 112, 112])});
      const f = out[session.outputNames[0]].data, n = Math.hypot(...f) || 1;
      for (let q = 0; q < 128; q++) sum[q] += f[q] / n;
    }
    const n = Math.hypot(...sum) || 1;
    return Float32Array.from(sum, v => v / n);
  }
  const faceAlike = (a, b) => a && b ? a.reduce((t, v, k) => t + v * b[k], 0) : -1;
  // the photo's hair as the grid over the plain head's picture: {hair, known} (one byte a cell)
  async function photoHair(src, L, map) {
    const seg = await segModel(), res = seg.segment(src), mk = res.categoryMask;
    try {
      const W = mk.width, H = mk.height, cls = mk.getAsUint8Array();
      const P = [], R = [];
      for (let k = 0; k < Math.min(468, L.length, map.L.length); k++) { P.push([L[k].x * src.width, L[k].y * src.height]); R.push([map.L[k][0], map.L[k][1]]); }
      const [c, s, tx, ty] = laySimilar(P, R), q = c * c + s * s || 1;
      const G = HAIR_GRID, cell = PH_SIZE / G, hair = new Uint8Array(G * G), known = new Uint8Array(G * G);
      // (B, short grey crops) the segmenter calls short grey or white hair "other" or even clothes, never hair, so an
      // elder's crop scored nothing against every style. Above the forehead (the head picture's point 10) and between
      // the face's sides, a cell of those classes whose colour is grey (little saturation, not dark) counts as hair.
      // A coloured hat stays a hat; face skin is left alone, as a brown crop's shading reads grey too.
      const grey = (PH.greyHair ?? HAIR_GREY) && map.L[10] && map.L[234] && map.L[454];
      const img = grey ? src.getContext("2d").getImageData(0, 0, src.width, src.height).data : null;
      const top = grey ? map.L[10][1] : 0, wide = grey ? 0.1 * Math.abs(map.L[454][0] - map.L[234][0]) : 0;
      const left = grey ? Math.min(map.L[234][0], map.L[454][0]) - wide : 0, right = grey ? Math.max(map.L[234][0], map.L[454][0]) + wide : 0;
      const greyAt = (px, py) => {   // (a 3 x 3 average, so one bright pixel doesn't decide)
        let r = 0, g = 0, b = 0, n = 0;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const X = Math.min(src.width - 1, Math.max(0, Math.floor(px) + dx)), Y = Math.min(src.height - 1, Math.max(0, Math.floor(py) + dy)), o = 4 * (Y * src.width + X);
          r += img[o]; g += img[o + 1]; b += img[o + 2]; n++;
        }
        const hi = Math.max(r, g, b) / n, lo = Math.min(r, g, b) / n;
        return hi >= HAIR_GREY_LIGHT && (hi - lo) / hi < HAIR_GREY_SAT;
      };
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const rx = (x + 0.5) * cell - tx, ry = (y + 0.5) * cell - ty;
        const px = (c * rx + s * ry) / q, py = (-s * rx + c * ry) / q;   // (back into the photo)
        if (px < 0 || py < 0 || px >= src.width || py >= src.height) continue;
        const mx = Math.min(W - 1, Math.floor(px * W / src.width)), my = Math.min(H - 1, Math.floor(py * H / src.height)), k = cls[my * W + mx];
        known[y * G + x] = 1; hair[y * G + x] = k === 1 ? 1 : 0;   // (class 1: hair)
        if (grey && k >= 4 && (y + 0.5) * cell < top && (x + 0.5) * cell > left && (x + 0.5) * cell < right && greyAt(px, py)) hair[y * G + x] = 1;   // (4 clothes, 5 other; not 3, face skin: a brown crop's shading is grey too)
      }
      return {hair, known};
    } finally { mk?.close?.(); res?.close?.(); }
  }
  // ---- (0.50) the closest outfits to a photo: the person's top and bottom colours and how much of each upper arm,
  // forearm, thigh and shin their clothes cover (the segmenter's clothes against its skin, read along the pose model's
  // limbs), against each outfit's own (studio_server.outfit_look). Only what the photo shows counts: a head-and-
  // shoulders photo is matched on the top alone. Ours, a guide.
  const LOOK_LIMBS = [[[11, 13], [12, 14]], [[13, 15], [14, 16]], [[23, 25], [24, 26]], [[25, 27], [26, 28]]];   // (upper arms, forearms, thighs, shins)
  async function photoLook(ph) {
    const src = ph.src, W = src.width, H = src.height, img = src.getContext("2d").getImageData(0, 0, W, H).data;
    const seg = await segModel(), res = seg.segment(src), mk = res?.categoryMask;
    let cls, mw, mh;
    try { if (!mk) throw new Error("the photo model found nothing"); mw = mk.width; mh = mk.height; cls = mk.getAsUint8Array().slice(); }
    finally { mk?.close?.(); res?.close?.(); }
    const kind = (x, y) => x < 0 || y < 0 || x >= W || y >= H ? -1 : cls[Math.min(mh - 1, Math.floor(y * mh / H)) * mw + Math.min(mw - 1, Math.floor(x * mw / W))];
    // (the person whose face this photo Sim has)
    const pm = await photoPoseOnce(), fb = ph.faces?.[ph.pick || 0]?.box, fx = fb ? (fb[0] + fb[2]) / 2 : 0.5, fy = fb ? (fb[1] + fb[3]) / 2 : 0.3;
    const P = (pm.detect(src).landmarks || []).map(L => [L, Math.hypot(L[0].x - fx, L[0].y - fy)]).sort((a, b) => a[1] - b[1])[0]?.[0] || null;
    if (!P) throw new Error("their body wasn't found in the photo");
    const pt = k => P[k] && (P[k].visibility ?? 1) > 0.5 && P[k].x >= 0 && P[k].x <= 1 && P[k].y >= 0 && P[k].y <= 1 ? [P[k].x * W, P[k].y * H] : null;
    const cloth = [0, 0, 0, 0], low = [0, 0, 0, 0], shin = [0, 0, 0, 0];
    const add = (acc, x, y) => { const o = 4 * (Math.floor(y) * W + Math.floor(x)); acc[0] += img[o]; acc[1] += img[o + 1]; acc[2] += img[o + 2]; acc[3]++; };
    const cover = LOOK_LIMBS.map((pairs, li) => {
      let c = 0, s = 0;
      for (const [i, j] of pairs) {
        const a = pt(i), b = pt(j); if (!a || !b) continue;
        for (let t = 0.15; t <= 0.86; t += 0.07) {
          const x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t, k = kind(x, y);
          if (k === 4) { c++; if (li === 2) add(low, x, y); if (li === 3) add(shin, x, y); } else if (k === 2) s++;   // (4: clothes, 2: skin)
        }
      }
      return c + s >= 4 ? c / (c + s) : -1;
    });
    const q = [11, 12, 24, 23].map(pt);   // (the top: between the shoulders and the hips)
    if (q.every(Boolean)) for (let u = 0.2; u <= 0.81; u += 0.1) for (let v = 0.15; v <= 0.86; v += 0.1) {
      const tx = q[0][0] + (q[1][0] - q[0][0]) * u, ty = q[0][1] + (q[1][1] - q[0][1]) * u, bx = q[3][0] + (q[2][0] - q[3][0]) * u, by = q[3][1] + (q[2][1] - q[3][1]) * u;
      const x = tx + (bx - tx) * v, y = ty + (by - ty) * v;
      if (kind(x, y) === 4) add(cloth, x, y);
    }
    else if (pt(11) && pt(12)) {   // (shoulders only: just below them)
      const [a, b] = [pt(11), pt(12)], dy = Math.abs(a[0] - b[0]) * 0.4;
      for (let u = 0.2; u <= 0.81; u += 0.1) { const x = a[0] + (b[0] - a[0]) * u, y = Math.min(H - 1, (a[1] + b[1]) / 2 + dy); if (kind(x, y) === 4) add(cloth, x, y); }
    }
    const mean = acc => acc[3] >= 3 ? [0, 1, 2].map(i => Math.round(acc[i] / acc[3])) : null;
    return {top: mean(cloth), low: mean(low) || mean(shin), cover};
  }
  // (Phase 2, 2.4) top colour, lower colour, each part covered, and colours compared as the eye sees them (Lab) rather
  // than as red, green and blue: from the clothes exam's tuning half, then on its held-back half right first 8 to 20 of
  // 85 Sims and in the top five 26 to 44 (was [2, 1.5, 1] in RGB; STAGE_LEDGER, phase 2)
  const LOOK_W = [3, 2, 0.5], LOOK_LAB = true;
  const labOf = c => { const f = v => { v /= 255; v = v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92; return v; }, [r, g, b] = c.map(f);
    const g3 = t => t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116, X = g3((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.9505), Y = g3(0.2126 * r + 0.7152 * g + 0.0722 * b), Z = g3((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.089);
    return [116 * Y - 16, 500 * (X - Y), 200 * (Y - Z)]; };
  function lookScore(me, o) {
    let d = 0, w = 0;
    const [wt, wl, wc] = PH.lookW || LOOK_W, lab = PH.lookLab ?? LOOK_LAB;
    const far = (a, b) => { if (!lab) return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) / 441.7; const p = labOf(a), q = labOf(b); return Math.min(1, Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) / 100); };
    const col = (a, b, k) => { if (!a) return; w += k; d += b ? k * far(a, b) : k * 0.5; };   // (the photo shows it, the outfit hasn't it: half against)
    col(me.top, o.top, wt); col(me.low, o.low, wl);
    me.cover.forEach((c, i) => { const oc = o.cover?.[i] ?? -1; if (c < 0) return; w += wc; d += wc * (oc < 0 ? 0.5 : Math.abs(c - oc)); });
    return w ? Math.max(0, 1 - 2.5 * d / w) : 0;   // (spread out: most outfits are within a few per cent of each other otherwise)
  }
  async function closestOutfits(ph, say) {
    const me = await photoLook(ph);
    if (!me.top && me.cover.every(c => c < 0)) throw new Error("their clothes couldn't be seen clearly in the photo");
    const all = [];
    let from = 0, total = 1;
    while (from < total) {
      const got = await api(`/api/studio/photo/outfits.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(ph.age || "Adult")}&sex=${ph.spec.sex}&from=${from}&n=25`);
      if (got?.error) throw new Error(got.error);
      total = got.total || 0; from += 25; all.push(...(got.items || []));
      say?.(Math.round(100 * Math.min(from, total) / Math.max(1, total)));
      if (!(got.items || []).length) break;
    }
    return all.filter(x => x[3]).map(([k, nm, f, look]) => [k, nm, f, lookScore(me, look)]).sort((a, b) => b[3] - a[3]);
  }
  // the hairstyles a Sim of this sex can wear, best first: [[key, name, file, score 0-1, colours], ...] (say: how far,
  // 0-100). One a style: its colours (the same outline) are grouped, as [[key, name, file], ...]
  const HAIR_FRINGE = 1, HAIR_SIDE = 1, HAIR_CROWN = 1, HAIR_TOL = 0;
  const HAIR_TURN_SIGN = 1;   // (13 Dec 2026: which way the server turns a hairstyle for drawHead's turn; checked on drawn Sims)   // (Phase 2, 2.4: see closestHair; set from the hair exam's tuning half)
  const hairIn = (list, colour) => list.find(x => x[3] === colour) || list.find(([, nm]) => new RegExp(`(?:_|[^a-z])${colour}${colour === "blond" ? "e?" : ""}$`, "i").test(nm)) || list[0];   // (Phase 2: by its hairtone first)
  async function closestHair(ph, map, say) {
    const ours = await photoHair(ph.src, ph.L, map), G = HAIR_GRID, half = PH_SIZE / 2 / map.S;
    const box = [map.cx - half, map.cx + half, map.cy - half, map.cy + half].map(v => Math.round(v * 1e4) / 1e4).join(",");
    // (13 Dec 2026) a turned photo: the outlines' meshes run the other way across from drawHead's (the columns are
    // swapped below for that), which face on hardly matters as the box is nearly centred; turned, the box and the
    // head's middle are mirrored for the server too. Measured on drawn Sims: their own style 0.61 overlap, not 0.16.
    const mir = map.turn && map.flip > 0, sbox = mir ? [-(map.cx + half), -(map.cx - half), map.cy - half, map.cy + half].map(v => Math.round(v * 1e4) / 1e4).join(",") : box;
    const age = ph.hairAge || "Adult";   // (0.72c: the age whose head made the map, so its own hairstyles are compared in its own box)
    ph.hairMask = {ours, box, flip: map.flip, src: ph.src, age};   // (0.67, D3: for making the chosen style to the photo)
    {   // (13 Dec 2026: the outline kept with the Sim, one a turn)
      const t = +(map.turn || 0).toFixed(3), list = (ph.lookHair || []).filter(x => x.turn !== t);
      ph.lookHair = [...list, {turn: t, grid: packBits(ours.hair)}];
    }
    const all = [];
    let from = 0, total = 1;
    while (from < total) {
      const got = await api(`/api/studio/photo/hairs.json?hood=${encodeURIComponent(S.scene.hood)}&age=${age}&sex=${ph.spec.sex}&box=${sbox}&from=${from}&n=40${map.turn ? `&turn=${((PH.hairTurnSign ?? HAIR_TURN_SIGN) * map.turn).toFixed(3)}&mid=${((mir ? -1 : 1) * map.mid[0]).toFixed(4)},${map.mid[1].toFixed(4)}` : ""}${PH.hairHead !== undefined ? `&head=${PH.hairHead ? 1 : 0}` : ""}`);
      if (got?.error) throw new Error(got.error);
      total = got.total || 0; from += 40; all.push(...got.items);
      say?.(Math.round(100 * Math.min(from, total) / Math.max(1, total)));
      if (!(got.items || []).length) break;
    }
    // (Phase 2, 2.4) where the outline counts more: the fringe (between the hairline and the brows, across the face)
    // and the sides (beside the face, from the eyes down), placed from the plain head's own face points (map.L, in the
    // drawing's pixels, the grid's way round); 1 and 1 is the plain overlap of 0.48-2.3
    const wF = PH.hairFringe ?? HAIR_FRINGE, wS = PH.hairSide ?? HAIR_SIDE, wC = PH.hairCrown ?? HAIR_CROWN, wmap = new Float32Array(G * G).fill(1);
    if ((wF !== 1 || wS !== 1 || wC !== 1) && map.L?.[10] && map.L?.[152]) {
      const c = v => v * G / PH_SIZE, top = c(map.L[10][1]), brow = c((map.L[105][1] + map.L[334][1]) / 2), eye = c((map.L[159][1] + map.L[386][1]) / 2);
      const xl = c(Math.min(map.L[234][0], map.L[454][0])), xr = c(Math.max(map.L[234][0], map.L[454][0])), fh = c(map.L[152][1]) - top;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const cx = x + 0.5, cy = y + 0.5;
        if (cy < top - 0.25 * fh && cx >= xl && cx <= xr) wmap[y * G + x] = wC;   // (the crown: nearly every style has hair there)
        else if (cy >= top - 0.25 * fh && cy <= brow && cx >= xl && cx <= xr) wmap[y * G + x] = wF;
        else if (cy >= eye && (cx < xl || cx > xr)) wmap[y * G + x] = wS;
      }
    }
    const out = [], groups = new Map();
    for (const [key, name, file, b, colour] of all) {
      if (!b) continue;
      const same = groups.get(b + "|" + file);
      if (same) { same.push([key, name, file, colour || ""]); continue; }
      const colours = [[key, name, file, colour || ""]]; groups.set(b + "|" + file, colours);
      const bits = Uint8Array.from(atob(b), ch => ch.charCodeAt(0));
      let both = 0, any = 0;
      const hs = new Uint8Array(G * G);
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const i = y * G + x, j = y * G + (map.flip < 0 ? x : G - 1 - x);   // (0.72c: the photo's hair is laid on drawHead's mirror picture, so its columns are swapped: the person's right side is the Sim's right)
        hs[i] = (bits[j >> 3] >> (j & 7)) & 1;
        if (!ours.known[i]) continue;
        const h = hs[i], p = ours.hair[i], w = wmap[i];
        if (h && p) both += w;
        if (h || p) any += w;
      }
      let score = any ? both / any : 0;
      const tol = PH.hairTol ?? HAIR_TOL;
      if (tol) {   // (Phase 2, 2.4: each side's hair counted as right when the other has hair within tol cells: forgives a small shift at the edges)
        const near = (m, x, y) => { for (let dy = -tol; dy <= tol; dy++) for (let dx = -tol; dx <= tol; dx++) { const u = x + dx, v = y + dy; if (u >= 0 && v >= 0 && u < G && v < G && m[v * G + u]) return true; } return false; };
        let ph = 0, phOk = 0, sh = 0, shOk = 0;
        for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
          const i = y * G + x;
          if (!ours.known[i]) continue;
          const w = wmap[i];
          if (ours.hair[i]) { ph += w; if (near(hs, x, y)) phOk += w; }
          if (hs[i]) { sh += w; if (near(ours.hair, x, y)) shOk += w; }
        }
        score = ph + sh ? (phOk + shOk) / (ph + sh) : 0;
      }
      out.push([key, name, file, score, colours]);
    }
    return out.sort((a, b) => b[3] - a[3]).map(x => { const [k, nm, f] = hairIn(x[4], ph.spec.hair); return [k, nm, f, x[3], x[4]]; });
  }
  // (13 Dec 2026) the closest hairstyles to every photo of them that shows their face (the first, and others at their
  // own turn), each style's overlap averaged over the photos; the first photo's search is kept for D3's shaping. Bench
  // only: on 60 drawn Sims with a face-on and a 0.6-radian picture it found their own style first 20 times and in the
  // top five 32, against 22 and 35 from the face-on picture alone, so the photo window searches the first photo.
  async function closestHairAll(ph, photos, map0, say) {
    const first = await closestHair(ph, map0, p => say?.(Math.round(p / (photos.length + 1))));
    if (!photos.length) return first;
    const sum = new Map(first.map(x => [x[2] + "|" + x[4].map(c => c[0]).join(), [x, x[3], 1]]));
    let k = 1;
    for (const m of photos) {
      const map = await headMapAt(ph.spec.sex, ph.hairAge || "Adult", (PH.yawSign ?? 1) * m.yaw).catch(() => null);
      if (map) {
        const other = new Proxy(ph, {get: (o, q) => q === "src" ? m.src : q === "L" ? m.L : q === "hairMask" ? undefined : o[q], set: (o, q, v) => { if (q !== "hairMask") o[q] = v; return true; }});
        const keep = ph.hairMask;
        const got = await closestHair(other, map, p => say?.(Math.round((100 * k + p) / (photos.length + 1)))).catch(e => { console.warn("hairstyles, another photo:", e); return null; });
        ph.hairMask = keep;
        for (const x of got || []) { const t = sum.get(x[2] + "|" + x[4].map(c => c[0]).join()); if (t) { t[1] += x[3]; t[2]++; } }
      }
      k++;
    }
    return [...sum.values()].map(([x, total, n]) => [x[0], x[1], x[2], total / n, x[4]]).sort((a, b) => b[3] - a[3]);
  }
  // (0.67, D3) The chosen hairstyle made to the photo's hair: the server moves the hair outside the head's outline in
  // or out smoothly round the head (studio_server.hair_shape_fit) and says how much closer its outline came. Kept
  // with the photo Sim as spec.hshape only when it helps; any other style, or none, drops it.
  async function hairShape(ph, key, truth) {
    delete ph.spec.hshape;
    const m = ph.hairMask;
    if (!(PH.hairShape ?? PHOTO_HAIR_SHAPE) || !m || m.src !== ph.src || !key) return null;
    const G = HAIR_GRID, hair = new Uint8Array(G * G / 8), known = new Uint8Array(G * G / 8);
    for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {   // (into the server's way round: a head drawn from behind is mirrored)
      const j = y * G + x, i = y * G + (m.flip < 0 ? x : G - 1 - x);   // (0.72c: as closestHair)
      if (m.ours.known[i]) known[j >> 3] |= 1 << (j & 7);
      if (m.ours.known[i] && m.ours.hair[i]) hair[j >> 3] |= 1 << (j & 7);
    }
    const b64 = a => btoa(String.fromCharCode(...a));
    const got = await api("/api/studio/photo/hairshape", {hood: S.scene.hood, age: m.age || "Adult", sex: ph.spec.sex, key, box: m.box.split(",").map(Number), hair: b64(hair), known: b64(known), ...(truth ? {truth} : {}), ...(PH.hairRange ? {range: PH.hairRange, k: PH.hairK} : {})});   // (hairRange, hairK: the bench's measuring)
    if (got?.error) throw new Error(got.error);
    if (got.shape?.length && ph.spec.style === key) ph.spec.hshape = got.shape;
    return got;
  }
  // which head point each of MediaPipe's face points sits on, for one sex and age (0.67, B11: each age's own head and
  // point order; worked out once per visit)
  const mapKey = (sex, age) => sex + (age && age !== "Adult" ? age : "");
  async function headMap(sex, age = "Adult") {
    const key = mapKey(sex, age);
    if (PH.maps.has(key)) return PH.maps.get(key);
    const spec = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown"};
    const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(age)}&spec=${encodeURIComponent(JSON.stringify(spec))}`);
    if (got?.error) throw new Error(got.error);
    const lm = await faceModelOnce();
    for (const opts of [{}, {vflip: true}, {back: true}, {back: true, vflip: true}]) {   // (the first way round the face is found)
      const h = await drawHead(got.face, PH_SIZE, opts);
      const r = lm.detect(h.cv), L = r.faceLandmarks?.[0];
      if (!L) continue;
      const vert = new Int32Array(L.length).fill(-1);
      for (let k = 0; k < Math.min(468, L.length); k++) {
        const px = L[k].x * PH_SIZE, py = L[k].y * PH_SIZE;
        let best = -1, bd = 36;   // (within 6 pixels)
        for (let v = 0; v < h.n; v++) {
          if (!h.seen[v]) continue;
          const d = (h.sx[v] - px) ** 2 + (h.sy[v] - py) ** 2;
          if (d < bd) { bd = d; best = v; }
        }
        vert[k] = best;
      }
      const map = {L: L.map(p => [p.x * PH_SIZE, p.y * PH_SIZE, p.z * PH_SIZE]), vert, S: h.S, flip: h.flip, opts, cx: h.cx, cy: h.cy, uv: b64(got.face.face.uv, Float32Array)};   // (Phase 2, 2.5: the head's UVs, for placing skin marks)
      PH.maps.set(key, map);
      return map;
    }
    throw new Error("the face model couldn't find the face on the game's plain head");
  }
  // (13 Dec 2026) the plain head's map as a photo taken turn radians round sees it: the same box, its face points found
  // again on the plain head drawn at that turn (for laying a turned photo's hair on the turned hairstyles' outlines)
  async function headMapAt(sex, age, turn) {
    const base = await headMap(sex, age);
    if (!turn) return base;
    const key = mapKey(sex, age) + "|t" + turn.toFixed(3);
    if (PH.maps.has(key)) return PH.maps.get(key);
    const spec = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown"};
    const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(age)}&spec=${encodeURIComponent(JSON.stringify(spec))}`);
    if (got?.error) throw new Error(got.error);
    const h = await drawHead(got.face, PH_SIZE, {...base.opts, turn: [turn, 0]}), L = (await faceModelOnce()).detect(h.cv).faceLandmarks?.[0];
    if (!L) return null;
    const map = {...base, L: L.map(p => [p.x * PH_SIZE, p.y * PH_SIZE, p.z * PH_SIZE]), S: h.S, cx: h.cx, cy: h.cy, turn, mid: h.mid};   // (the turned drawing's own scale and middle)
    PH.maps.set(key, map);
    return map;
  }
  // the turn, size and shift that best lays points Q on points R (Horn's method: a quaternion from the 4x4 matrix's
  // largest eigenvector, found by repeated multiplication)
  function lay(Q, R) {
    const n = Q.length, mq = [0, 1, 2].map(i => Q.reduce((s, p) => s + p[i], 0) / n), mr = [0, 1, 2].map(i => R.reduce((s, p) => s + p[i], 0) / n);
    const S3x = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    for (let k = 0; k < n; k++) for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) S3x[i][j] += (Q[k][i] - mq[i]) * (R[k][j] - mr[j]);
    const [[xx, xy, xz], [yx, yy, yz], [zx, zy, zz]] = S3x;
    const Nm = [[xx + yy + zz, yz - zy, zx - xz, xy - yx], [yz - zy, xx - yy - zz, xy + yx, zx + xz], [zx - xz, xy + yx, -xx + yy - zz, yz + zy], [xy - yx, zx + xz, yz + zy, -xx - yy + zz]];
    const q = topEigen(Nm), rot = [q[1], q[2], q[3], q[0]];   // ([x, y, z, w], as S3's)
    let num = 0, den = 0;
    const rq = Q.map(p => M.qrot(rot, M.sub(p, mq)));
    for (let k = 0; k < n; k++) { num += M.dot(rq[k], M.sub(R[k], mr)); den += M.dot(rq[k], rq[k]); }
    const s = den ? num / den : 1;
    return rq.map(p => M.add(M.scale(p, s), mr));
  }
  // the eigenvector of a symmetric 4x4 matrix with the largest eigenvalue (Jacobi's method)
  function topEigen(A0) {
    const A = A0.map(r => r.slice()), V = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]];
    for (let sweep = 0; sweep < 50; sweep++) {
      let off = 0;
      for (let p = 0; p < 4; p++) for (let q = p + 1; q < 4; q++) off += A[p][q] * A[p][q];
      if (off < 1e-20) break;
      for (let p = 0; p < 4; p++) for (let q = p + 1; q < 4; q++) {
        if (Math.abs(A[p][q]) < 1e-30) continue;
        const th = (A[q][q] - A[p][p]) / (2 * A[p][q]), t = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1)), c = 1 / Math.sqrt(t * t + 1), s = t * c;
        for (let k = 0; k < 4; k++) { const akp = A[k][p], akq = A[k][q]; A[k][p] = c * akp - s * akq; A[k][q] = s * akp + c * akq; }
        for (let k = 0; k < 4; k++) { const apk = A[p][k], aqk = A[q][k]; A[p][k] = c * apk - s * aqk; A[q][k] = s * apk + c * aqk; }
        for (let k = 0; k < 4; k++) { const vkp = V[k][p], vkq = V[k][q]; V[k][p] = c * vkp - s * vkq; V[k][q] = s * vkp + c * vkq; }
      }
    }
    const best = [0, 1, 2, 3].reduce((b, i) => (A[i][i] > A[b][b] ? i : b), 0), v = V.map(r => r[best]), m = Math.hypot(...v) || 1;
    return v.map(x => x / m);
  }
  // the photo's colours at a few face points: skin (cheeks, forehead), eyes (the middle of each iris), hair (above
  // the forehead); each matched to the nearest of the game's choices
  // sRGB 0-1 to CIE L*a*b* (D65)
  function toLab(c) {
    const lin = v => v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92, [r, g, b] = c.map(lin);
    const f = t => t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116;
    const X = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047), Y = f(0.2126 * r + 0.7152 * g + 0.0722 * b), Z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
    return [116 * Y - 16, 500 * (X - Y), 200 * (Y - Z)];
  }
  // the photo's colours: skin by the cheeks' and forehead's brightness; eyes from the middle of each iris (too dark to
  // tell: dark brown); (0.62) hair from the segmenter's own hair (class 1) round this face, from its lit pixels (see
  // pick), else the spot above the forehead. Measured on ten portraits: hair 8 right (grey included) against 4 from the spot (short and
  // tied-back hair put the spot on skin or the background, read as red). Skin by the segmenter's face skin, by its
  // typology angle (ITA) or against the whites of the eyes did no better than brightness, so it stays as it was.
  // ---- (Phase 2, 2.5) Skin marks from a photo: moles, freckles, scars and birthmarks.
  // Found inside the face's own skin (the face's outline less the eyes, brows, lips and nostrils, and only where the
  // segmenter finds face skin), after the light is evened: each pixel against the mean of the skin round it (a blur
  // of about a twentieth of the face, over the skin alone), so the face's own shading cancels. What stands out darker
  // than the skin by several times the skin's own noise, in small connected areas, is a candidate; it's then judged
  // by its size and shape (a mole is small and round, a scar long and thin, freckles many small spots together, a
  // birthmark a larger soft patch of another colour) and by where it is on the face's form: the folds beside the
  // nose and mouth, under the eyes, under the nose, the chin's crease and the outline's edge are where shadows fall,
  // so nothing is taken there. A highlight is never a mark (only darker areas count, and light scars only when long
  // and thin). Measured on a labelled photo set (STAGE_LEDGER, phase 2): 16% of real marks found and about 71 false
  // ones in five photos, far from the 80% and one asked for, so PHOTO_MARKS stays off and (owner, 13 Dec 2026) the Find
  // skin marks button is hidden (PHOTO_MARKS_FIND) until a better finder is measured. Marks already saved with a photo
  // Sim are still drawn and listed, each with its tick box.
  const PHOTO_MARKS = false, PHOTO_MARKS_FIND = false;
  const MARK_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109];
  const MARK_HOLES = [
    [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246], [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466],   // (the eyes)
    [70, 63, 105, 66, 107, 55, 65, 52, 53, 46], [300, 293, 334, 296, 336, 285, 295, 282, 283, 276],   // (the brows)
    [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]];   // (the lips)
  // (where shadows fall on the face's form: [from, to, width in face widths]; the nose's wings, the nostrils and the
  // folds to the mouth's corners, under each eye, the groove under the nose and the chin's crease)
  const MARK_SHADOWS = [[129, 61, 0.035], [358, 291, 0.035], [98, 98, 0.045], [327, 327, 0.045], [2, 0, 0.03], [145, 145, 0.05], [374, 374, 0.05],
                        [133, 133, 0.035], [362, 362, 0.035], [17, 17, 0.045], [168, 6, 0.02]];
  const MARK_SET = {k: 3.2, minD: 7, mole: [0.006, 0.035], freckle: [0.003, 0.009], scar: 0.05, edge: 0.035, blur: 0.05};
  function inPoly(x, y, poly) { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; }
  function segDist(px, py, a, b) { const dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / l)) : 0; return Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy); }
  async function skinMarks(src, L, o = {}) {
    const set = {...MARK_SET, ...(PH.markSet || {}), ...(o.set || {})}, W0 = src.width, H0 = src.height;
    const P0 = L.slice(0, 468).map(p => [p.x * W0, p.y * H0]);
    const xs = MARK_OVAL.map(k => P0[k][0]), ys = MARK_OVAL.map(k => P0[k][1]);
    const bx0 = Math.max(0, Math.min(...xs)), by0 = Math.max(0, Math.min(...ys)), bx1 = Math.min(W0, Math.max(...xs)), by1 = Math.min(H0, Math.max(...ys));
    const fw0 = bx1 - bx0; if (fw0 < 60) return [];   // (too small a face to see marks on)
    const sc = Math.min(1, 360 / fw0), W = Math.max(8, Math.round((bx1 - bx0) * sc)), H = Math.max(8, Math.round((by1 - by0) * sc)), F = W;
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const g = cv.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(src, bx0, by0, bx1 - bx0, by1 - by0, 0, 0, W, H);
    const px = g.getImageData(0, 0, W, H).data, P = P0.map(([x, y]) => [(x - bx0) * sc, (y - by0) * sc]);
    // (the segmenter's face skin, when it starts: hair over the forehead, glasses and hands left out)
    let skinCls = null;
    try { const seg = await segModel(), res = seg.segment(src), mk = res.categoryMask; try { skinCls = {cls: mk.getAsUint8Array().slice(), MW: mk.width, MH: mk.height}; } finally { mk?.close?.(); res?.close?.(); } } catch (e) { console.warn("skin marks: the segmenter", e); }
    const oval = MARK_OVAL.map(k => P[k]), holes = MARK_HOLES.map(h => h.map(k => P[k])), shade = MARK_SHADOWS.map(([a, b, w]) => [P[a], P[b], w * F]);
    const mask = new Uint8Array(W * H), Y = new Float32Array(W * H), edge = set.edge * F;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x, o4 = 4 * i; Y[i] = 0.2126 * px[o4] + 0.7152 * px[o4 + 1] + 0.0722 * px[o4 + 2];
      if (!inPoly(x, y, oval) || holes.some(h => inPoly(x, y, h))) continue;
      if (skinCls) { const sx = Math.floor((bx0 + x / sc) * skinCls.MW / W0), sy = Math.floor((by0 + y / sc) * skinCls.MH / H0); if (skinCls.cls[Math.min(skinCls.MH - 1, sy) * skinCls.MW + Math.min(skinCls.MW - 1, sx)] !== 3) continue; }
      mask[i] = 1;
    }
    // (the skin's edge, eroded: the hairline and the jaw's shadow)
    const er = Math.max(1, Math.round(edge)), inner = new Uint8Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x; if (!mask[i]) continue;
      let ok = true;
      for (const [dx, dy] of [[er, 0], [-er, 0], [0, er], [0, -er], [er * 0.7, er * 0.7], [-er * 0.7, er * 0.7], [er * 0.7, -er * 0.7], [-er * 0.7, -er * 0.7]]) {
        const xx = Math.round(x + dx), yy = Math.round(y + dy); if (xx < 0 || yy < 0 || xx >= W || yy >= H || !mask[yy * W + xx]) { ok = false; break; } }
      inner[i] = ok ? 1 : 0;
    }
    // (the light evened: each pixel against the mean of the skin round it, by box sums over the skin alone)
    const R = Math.max(2, Math.round(set.blur * F)), sum = new Float64Array((W + 1) * (H + 1)), cnt = new Float64Array((W + 1) * (H + 1));
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x, j = (y + 1) * (W + 1) + x + 1; sum[j] = sum[j - 1] + sum[j - W - 1] - sum[j - W - 2] + (mask[i] ? Y[i] : 0); cnt[j] = cnt[j - 1] + cnt[j - W - 1] - cnt[j - W - 2] + mask[i]; }
    const box = (A, x0, y0, x1, y1) => A[y1 * (W + 1) + x1] - A[y0 * (W + 1) + x1] - A[y1 * (W + 1) + x0] + A[y0 * (W + 1) + x0];
    const D = new Float32Array(W * H), vals = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x; if (!inner[i]) continue;
      const x0 = Math.max(0, x - R), y0 = Math.max(0, y - R), x1 = Math.min(W, x + R + 1), y1 = Math.min(H, y + R + 1), n = box(cnt, x0, y0, x1, y1);
      if (n < 8) continue;
      D[i] = box(sum, x0, y0, x1, y1) / n - Y[i]; vals.push(D[i]);
    }
    if (vals.length < 200) return [];
    vals.sort((a, b) => a - b);
    const med = vals[vals.length >> 1], mad = vals.map(v => Math.abs(v - med)).sort((a, b) => a - b)[vals.length >> 1], sig = Math.max(1, 1.4826 * mad);
    const thr = Math.max(set.minD, med + set.k * sig);
    // (connected areas darker than the threshold; a light area only for a scar)
    const lab = new Int32Array(W * H).fill(-1), blobs = [];
    for (const sign of [1, -1]) for (let s0 = 0; s0 < W * H; s0++) {
      if (lab[s0] >= 0 || !inner[s0] || sign * (D[s0] - med) < thr - med) continue;
      const id = blobs.length, st = [s0], pts = []; lab[s0] = id;
      while (st.length) { const i = st.pop(); pts.push(i); const x = i % W, y = (i / W) | 0;
        for (const j of [x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, y > 0 ? i - W : -1, y < H - 1 ? i + W : -1]) if (j >= 0 && lab[j] < 0 && inner[j] && sign * (D[j] - med) >= (thr - med) * 0.6) { lab[j] = id; st.push(j); } }
      if (pts.length > 0.02 * F * F) { blobs.push(null); continue; }   // (far too big: a shadow or a fold, not a mark)
      let mx = 0, my = 0, dsum = 0, cr = 0, cg = 0, cb = 0;
      for (const i of pts) { mx += i % W; my += (i / W) | 0; dsum += D[i]; cr += px[4 * i]; cg += px[4 * i + 1]; cb += px[4 * i + 2]; }
      const n = pts.length; mx /= n; my /= n;
      let sxx = 0, syy = 0, sxy = 0; for (const i of pts) { const dx = i % W - mx, dy = ((i / W) | 0) - my; sxx += dx * dx; syy += dy * dy; sxy += dx * dy; }
      sxx /= n; syy /= n; sxy /= n;
      const tr = sxx + syy, det = sxx * syy - sxy * sxy, l1 = tr / 2 + Math.sqrt(Math.max(0, tr * tr / 4 - det)), l2 = Math.max(0.08, tr / 2 - Math.sqrt(Math.max(0, tr * tr / 4 - det)));
      blobs.push({n, x: mx, y: my, d: dsum / n, sign, elong: Math.sqrt(l1 / l2), len: 4 * Math.sqrt(l1), wid: 4 * Math.sqrt(l2), turn: 0.5 * Math.atan2(2 * sxy, sxx - syy), rgb: [cr / n, cg / n, cb / n]});
    }
    const shadowed = b => shade.some(([a, c, w]) => segDist(b.x, b.y, a, c) < w);
    const marks = [], freck = [];
    for (const b of blobs) {
      if (!b || shadowed(b)) continue;
      const diam = 2 * Math.sqrt(b.n / Math.PI) / F;
      if (b.elong >= 3 && b.len / F >= set.scar && b.d * b.sign > 0) marks.push({...b, k: "scar"});
      else if (b.sign < 0) continue;
      else if (diam >= set.mole[0] && diam <= set.mole[1] && b.elong < 2.2 && b.d >= Math.max(set.minD * 1.4, 1.2 * thr)) marks.push({...b, k: "mole"});
      else if (diam >= set.freckle[0] && diam < set.mole[0] * 1.5 && b.elong < 2.5) freck.push(b);
      else if (diam > set.mole[1] && diam <= 0.15 && b.elong < 2.5) marks.push({...b, k: "birthmark"});
    }
    // (freckles: eight or more small spots near each other make one patch; fewer are left out, as noise or pores)
    const used = new Set();
    for (const f of freck) {
      if (used.has(f)) continue;
      const near = freck.filter(q => !used.has(q) && Math.hypot(q.x - f.x, q.y - f.y) < 0.18 * F);
      if (near.length < 8) continue;
      near.forEach(q => used.add(q));
      const mx = near.reduce((t, q) => t + q.x, 0) / near.length, my = near.reduce((t, q) => t + q.y, 0) / near.length;
      const r = Math.max(...near.map(q => Math.hypot(q.x - mx, q.y - my))) + 2;
      const rgb = [0, 1, 2].map(c => near.reduce((t, q) => t + q.rgb[c], 0) / near.length);
      marks.push({k: "freckles", x: mx, y: my, n: near.length, rad: r, d: near.reduce((t, q) => t + q.d, 0) / near.length, sign: 1, elong: 1, turn: 0, rgb, len: 2 * r, wid: 2 * r});
    }
    // (back in the photo's own pixels; the strongest first, at most 40)
    return marks.sort((a, b) => b.d * Math.sqrt(b.n) - a.d * Math.sqrt(a.n)).slice(0, 40).map(m => ({
      k: m.k, x: bx0 + m.x / sc, y: by0 + m.y / sc, len: m.len / sc, wid: m.wid / sc, turn: m.turn, n: m.n, rad: (m.rad || 0) / sc,
      rgb: m.rgb.map(v => Math.round(v)), contrast: +(m.d / sig).toFixed(2), where: markPlace(P0, bx0 + m.x / sc, by0 + m.y / sc)}));
  }
  // (a mark's place in words, from the person's own side: "left cheek", "forehead", "chin"...)
  function markPlace(P, x, y) {
    const nose = P[1], browY = (P[105][1] + P[334][1]) / 2, mouthY = (P[13][1] + P[14][1]) / 2, side = x > nose[0] ? "left" : "right";   // (the photo's right is the person's left)
    const fw = Math.abs(P[454][0] - P[234][0]) || 1, off = Math.abs(x - nose[0]) / fw;
    if (y < browY) return "forehead";
    if (y > mouthY + 0.06 * fw) return off < 0.12 ? "chin" : `${side} jaw`;
    if (off < 0.08) return y < mouthY - 0.08 * fw ? "nose" : "upper lip";
    return y > mouthY - 0.02 * fw ? `${side} of the mouth` : `${side} cheek`;
  }
  // The marks laid on the head's texture: each mark's middle in the triangle of matched face points round it (the
  // photo's points to the head's vertices, headMap), interpolated across that triangle into the head's UVs, and its
  // size and turn carried by the same triangle's stretch. Gives the photo Sim's stored marks (studio_server.MARK_KINDS).
  function marksOnHead(marks, L, W, H, map) {
    if (!map?.uv) return [];
    const pts = [];
    for (let k = 0; k < Math.min(468, L.length); k++) if (map.vert[k] >= 0) pts.push([L[k].x * W, L[k].y * H, map.vert[k]]);
    const uvOf = v => [map.uv[2 * v], map.uv[2 * v + 1]], out = [];
    for (const m of marks) {
      const near = pts.map(p => [p, Math.hypot(p[0] - m.x, p[1] - m.y)]).sort((a, b) => a[1] - b[1]).slice(0, 10).map(x => x[0]);
      let best = null;
      for (let a = 0; a < near.length; a++) for (let b = a + 1; b < near.length; b++) for (let c = b + 1; c < near.length; c++) {
        const A = near[a], B = near[b], C = near[c], den = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1]);
        if (Math.abs(den) < 1e-6) continue;
        const wa = ((B[1] - C[1]) * (m.x - C[0]) + (C[0] - B[0]) * (m.y - C[1])) / den, wb = ((C[1] - A[1]) * (m.x - C[0]) + (A[0] - C[0]) * (m.y - C[1])) / den, wc = 1 - wa - wb;
        if (wa < -0.02 || wb < -0.02 || wc < -0.02) continue;
        const area = Math.abs(den);
        if (!best || area < best.area) best = {A, B, C, wa, wb, wc, area};
      }
      if (!best) continue;
      const {A, B, C, wa, wb, wc} = best, ua = uvOf(A[2]), ub = uvOf(B[2]), uc = uvOf(C[2]);
      const u = wa * ua[0] + wb * ub[0] + wc * uc[0], v = wa * ua[1] + wb * ub[1] + wc * uc[1];
      // (the triangle's stretch, photo pixels to texture: J = [uv(B)-uv(A), uv(C)-uv(A)] * inverse([B-A, C-A]))
      const p1 = [B[0] - A[0], B[1] - A[1]], p2 = [C[0] - A[0], C[1] - A[1]], q1 = [ub[0] - ua[0], ub[1] - ua[1]], q2 = [uc[0] - ua[0], uc[1] - ua[1]];
      const dp = p1[0] * p2[1] - p1[1] * p2[0]; if (Math.abs(dp) < 1e-6) continue;
      const inv = [[p2[1] / dp, -p2[0] / dp], [-p1[1] / dp, p1[0] / dp]];
      const J = [[q1[0] * inv[0][0] + q2[0] * inv[1][0], q1[0] * inv[0][1] + q2[0] * inv[1][1]], [q1[1] * inv[0][0] + q2[1] * inv[1][0], q1[1] * inv[0][1] + q2[1] * inv[1][1]]];
      const along = [Math.cos(m.turn), Math.sin(m.turn)], across = [-Math.sin(m.turn), Math.cos(m.turn)];
      const tA = [J[0][0] * along[0] + J[0][1] * along[1], J[1][0] * along[0] + J[1][1] * along[1]], tC = [J[0][0] * across[0] + J[0][1] * across[1], J[1][0] * across[0] + J[1][1] * across[1]];
      const la = Math.hypot(...tA) * (m.k === "freckles" ? m.rad : m.len / 2), lc = Math.hypot(...tC) * (m.k === "freckles" ? m.rad : m.wid / 2);
      const r = Math.max(0.0008, Math.min(0.08, m.k === "freckles" ? Math.max(la, lc) : Math.min(la, lc)));
      const e = m.k === "freckles" ? 1 : Math.max(1, Math.min(12, Math.max(la, lc) / Math.max(1e-5, Math.min(la, lc))));
      const hex = "#" + m.rgb.map(x => Math.max(0, Math.min(255, Math.round(x))).toString(16).padStart(2, "0")).join("");
      out.push({k: m.k, u: +Math.max(0, Math.min(1, u)).toFixed(4), v: +Math.max(0, Math.min(1, v)).toFixed(4), r: +r.toFixed(5), e: +e.toFixed(2),
        t: +Math.atan2(tA[1], tA[0]).toFixed(3), c: hex, a: m.k === "freckles" ? 0.55 : m.k === "birthmark" ? 0.4 : 0.75, ...(m.k === "freckles" ? {n: Math.max(1, Math.min(80, m.n))} : {}), where: m.where});
    }
    return out;
  }
  // (the marks found on a photo, laid on the head, each mark's colour moved from the photo's skin to the Sim's: its
  // colour over the photo's skin colour, times the game skin's)
  async function photoMarks(ph) {
    if (!ph.src || !ph.L) return [];
    const found = await skinMarks(ph.src, ph.L), map = await headMap(ph.spec.sex, ph.age || "Adult");
    const out = marksOnHead(found, ph.L, ph.src.width, ph.src.height, map);
    const cu = customNow(ph.spec.sex, ph.age || "Adult"), game = cu?.game?.skin?.[ph.spec.tone], hex = ph.codes?.skin;
    if (game && /^#[0-9a-f]{6}$/.test(hex || "")) {
      const photo = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
      for (const m of out) m.c = "#" + [1, 3, 5].map((i, k) => Math.max(0, Math.min(255, Math.round(parseInt(m.c.slice(i, i + 2), 16) / Math.max(20, photo[k]) * game[k]))).toString(16).padStart(2, "0")).join("");
    }
    return out;
  }
  const markName = m => `${{mole: "Mole", freckles: "Freckles", scar: "Scar", birthmark: "Birthmark"}[m.k] || "Mark"}${m.where ? ", " + m.where : ""}`;

  // (Phase 2, 2.3) Check for closer matches, for a saved photo Sim: their colours, make-up, hairstyle and clothes
  // matched again against everything there is now (custom content and Studio's made items included). From the kept
  // photo where there is one; otherwise from the photo's colours stored with them (codes), and nothing else. Gives
  // the changes only, each [{what, before, after, apply(spec)}]; the dialog lists them and changes nothing until the
  // player picks some.
  const toneName = (sp, cu) => sp.skin ? (cu?.skin?.find(x => x.id === sp.skin)?.name || "Custom skin") : TONES.find(t => t[0] === sp.tone)?.[1] || "";
  const eyeName = (sp, cu) => sp.eyeg ? (cu?.eye?.find(x => x.id === sp.eyeg)?.name || "Custom eyes") : EYES.find(t => t[0] === sp.eye)?.[1] || "";
  const hairName = (sp, cu) => sp.hairg ? (cu?.hair?.find(x => x.id === sp.hairg)?.name || "Custom colour") : HAIRS.find(t => t[0] === sp.hair)?.[1] || "";
  async function closerMatches(ph, say) {
    const sp = ph.spec, age = ph.age || "Adult", cu = await customLoad(sp.sex, age), out = [];
    if (!MAKEUP) await makeupTable();
    let col = null;
    if (ph.L && ph.src) { say?.("Reading the colours in the photo…"); col = await photoColours(ph.src, ph.L, cu); }
    else if (sp.codes) {   // (no photo: the colours read from it when they were made)
      const lab = k => sp.codes[k] && toLab([1, 3, 5].map(i => parseInt(sp.codes[k].slice(i, i + 2), 16) / 255));
      col = {tone: sp.tone, eye: sp.eye, hair: sp.hair, custom: {}};
      const sk = skinLitEnough(lab("skin")) && customColour(lab("skin"), cu?.skin, cu?.game?.skin, AREA_SKIN_LAB, "tone", sp.tone);
      if (sk) { col.custom.skin = sk.id; col.tone = sk.tone; }
      const ey = lab("eye") && customColour(lab("eye"), cu?.eye, cu?.game?.eye, AREA_EYE_LAB, "eye", sp.eye);
      if (ey) { col.custom.eyeg = ey.id; col.eye = ey.eye; }
      const hr = lab("hair") && customColour(lab("hair"), cu?.hair, cu?.game?.hair, GAME_HAIR_LAB, sp.hair === "grey" ? "" : "hair", sp.hair);
      if (hr) { col.custom.hairg = hr.id; col.hair = hr.hair; }
    }
    if (col) {
      const after = {...sp, tone: col.tone, eye: col.eye, hair: col.hair, skin: col.custom?.skin, eyeg: col.custom?.eyeg, hairg: col.custom?.hairg};
      const same = (a, b) => (a || "") === (b || "");
      if (!same(after.skin, sp.skin) || (!after.skin && after.tone !== sp.tone))
        out.push({what: "Skin", before: toneName(sp, cu), after: toneName(after, cu), apply: s => { s.tone = after.tone; if (after.skin) s.skin = after.skin; else delete s.skin; }});
      if (!same(after.eyeg, sp.eyeg) || (!after.eyeg && after.eye !== sp.eye))
        out.push({what: "Eyes", before: eyeName(sp, cu), after: eyeName(after, cu), apply: s => { s.eye = after.eye; if (after.eyeg) s.eyeg = after.eyeg; else delete s.eyeg; }});
      if (!same(after.hairg, sp.hairg) || (!after.hairg && after.hair !== sp.hair))
        out.push({what: "Hair colour", before: hairName(sp, cu), after: hairName(after, cu), apply: s => { s.hair = after.hair; if (after.hairg) s.hairg = after.hairg; else delete s.hairg; }});
    }
    if (ph.L && ph.src) {
      const m = makeupColours(ph.src, ph.L), lip = suggestLipstick(m, sp.sex, age), beard = suggestBeard(m, sp.sex, age);
      const lipName = t => MAKEUP?.lipstick?.items?.find(i => i.tex === t)?.name || "None";
      if (lip && lip !== sp.makeup?.lipstick && !sp.cmk?.lipstick)
        out.push({what: "Lipstick", before: lipName(sp.makeup?.lipstick), after: lipName(lip), apply: s => { s.makeup = {...(s.makeup || {}), lipstick: lip}; }});
      if (beard && beard !== (sp.beard || "") && !sp.cmk?.beard && !sp.cmk?.stubble)
        out.push({what: "Facial hair", before: BEARDS.find(b => b[0] === (sp.beard || ""))?.[1] || "None", after: BEARDS.find(b => b[0] === beard)?.[1] || beard, apply: s => { s.beard = beard; }});
      try {
        say?.("Comparing the hairstyles…");
        ph.hairAge = age;
        const hs = await closestHair(ph, await headMap(sp.sex, age), pct => say?.(`Comparing the hairstyles: ${pct}%`));
        const top = hs[0], mine = hs.findIndex(x => x[0] === sp.style || x[4]?.some(c => c[0] === sp.style));
        if (top && mine !== 0) { ph.styles = hs.slice(0, 5); out.push({what: "Hairstyle", before: sp.sname || "The game's", after: top[1], apply: s => { s.style = top[0]; s.sname = top[1].slice(0, 120); delete s.hshape; }}); }
      } catch (er) { console.warn("closer matches, hair:", er); }
      try {
        say?.("Comparing the outfits…");
        const os = await closestOutfits(ph, pct => say?.(`Comparing the outfits: ${pct}%`)), top = os[0];
        if (top && top[0] !== sp.outfit && (!sp.outfit || os.findIndex(x => x[0] === sp.outfit) !== 0)) { ph.outfits = os.slice(0, 5); out.push({what: "Clothes", before: sp.oname || "The game's", after: top[1], apply: s => { s.outfit = top[0]; s.oname = top[1].slice(0, 120); }}); }
      } catch (er) { console.warn("closer matches, clothes:", er); }
    }
    return out;
  }
  function marksHtml(ph, sp) {
    const list = sp.marks || [], find = PH.marksFind ?? PHOTO_MARKS_FIND;
    if (!list.length && !(ph.L && find)) return "";
    return `<div class="sc-phmarks"><p class="hint">${list.length ? "Skin marks from the photo. Untick any to leave it off." : ph.marksLooked ? "No skin marks found in the photo." : "Moles, freckles, scars and birthmarks can be drawn from the photo."}</p>`
      + list.map((m, i) => `<label class="sc-check"><input type="checkbox" id="scPhMark-${i}"${m.off ? "" : " checked"}> ${esc(markName(m))}</label>`).join("")
      + (ph.L && find ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhMarksFind" title="Looks for moles, freckles, scars and birthmarks in the photo"${ph.finding ? " disabled" : ""}>${list.length || ph.marksLooked ? "Find skin marks again" : "Find skin marks"}</button></div>` : "") + `</div>`;
  }
  // (Phase 4b, item 23) The photo's cheek, hair and eye beside the colours chosen for them, to check before saving;
  // with (item 21) a click on something white or grey to even the light, and (item 24) a note when none of the game's
  // four hair colours is close to the photo's
  const HAIR_FAR = 19;   // (CIE76 from the nearest of the game's four, middle tones: the tuning exam's 95th percentile, 18.9; 17.4 held back; 7% of Monk photos)
  function fromLab([L, a, b]) {
    const fy = (L + 16) / 116, fx = fy + a / 500, fz = fy - b / 200, inv = t => t ** 3 > 216 / 24389 ? t ** 3 : (116 * t - 16) / (24389 / 27);
    const X = inv(fx) * 0.95047, Y = inv(fy), Z = inv(fz) * 1.08883;
    const r = 3.2406 * X - 1.5372 * Y - 0.4986 * Z, g = -0.9689 * X + 1.8758 * Y + 0.0415 * Z, bl = 0.0557 * X - 0.204 * Y + 1.057 * Z;
    const gam = v => { v = Math.max(0, Math.min(1, v)); return Math.round(255 * (v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v)); };
    return "#" + [r, g, bl].map(v => gam(v).toString(16).padStart(2, "0")).join("");
  }
  function chosenColours(sp, cu) {
    const rgbHex = c => c && "#" + c.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, "0")).join("");
    const sk = sp.skin && cu?.skin?.find(x => x.id === sp.skin), ey = sp.eyeg && cu?.eye?.find(x => x.id === sp.eyeg), hr = sp.hairg && cu?.hair?.find(x => x.id === sp.hairg);
    const htab = (PH.hairMid ?? PHOTO_HAIR_MID) ? GAME_HAIR_LAB_MID : GAME_HAIR_LAB;
    return {cheek: rgbHex(sk?.rgb) || (AREA_SKIN_LAB[sp.tone] && fromLab(AREA_SKIN_LAB[sp.tone])),
            hair: rgbHex(hr?.rgb) || (htab[sp.hair] && fromLab(htab[sp.hair])),
            eye: rgbHex(ey?.rgb) || (AREA_EYE_LAB[sp.eye] && fromLab(AREA_EYE_LAB[sp.eye]))};
  }
  function colourCheckHtml(ph, sp, cu) {
    const ch = chosenColours(sp, cu), sw = c => `<span class="sc-phsw" style="background:${c}"></span>`;
    const rows = [["cheek", "Cheek"], ["hair", "Hair"], ["eye", "Eye"]].filter(([k]) => ch[k]).map(([k, t]) =>
      `<div class="sc-phcc"><canvas data-ph-crop="${k}" width="40" height="40" aria-hidden="true"></canvas>${sw(ch[k])}<span>${t}</span></div>`).join("");
    const far = ph.hairGap > HAIR_FAR && !sp.hairg && !ph.age?.startsWith("Elder");
    return `<div class="sc-phccs" role="group" aria-label="The photo beside the colours chosen"><p class="hint">The photo (left) beside the colour chosen (right). Light in the photo can make them look different.</p><div class="sc-phccrow">${rows}</div>`
      + `<div class="sc-tools">${ph.refPick ? `<span class="hint" aria-live="polite">Click something white or grey in the photo.</span><button type="button" class="btn small" id="scPhRefNo">Cancel</button>`
        : `<button type="button" class="btn small" id="scPhRef" title="Evens the photo's light, for truer colours">Click something white or grey</button>`
          + (ph.ref ? `<button type="button" class="btn small" id="scPhRefOff" title="Reads the colours without it">Forget the white point</button>` : "")}</div>`
      + (far ? `<p class="hint sc-phfar">None of the game's four hair colours is close to the photo's. Save, then use <strong>Hair in the photo's colour</strong> under In the game to make it.</p>` : "")
      + `</div>`;
  }
  function drawColourCrops(box, ph) {
    const src = ph.leadSrc || ph.src, L = ph.leadL || ph.L;
    if (!src || !L) return;
    const W = src.width, H = src.height, P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const ir = L.length > 471 ? Math.hypot(P(469)[0] - P(471)[0], P(469)[1] - P(471)[1]) / 2 : face * 0.02;
    const at = {cheek: [...P(205), face * 0.06], hair: [P(10)[0], P(10)[1] - face * 0.14, face * 0.07], eye: [...(L.length > 468 ? P(468) : P(159)), Math.max(2, ir * 1.3)]};
    for (const c of box.querySelectorAll("[data-ph-crop]")) {
      const [x, y, r] = at[c.dataset.phCrop] || [], g = c.getContext("2d");
      if (r) g.drawImage(src, x - r, y - r, 2 * r, 2 * r, 0, 0, c.width, c.height);
    }
  }
  function photoCheckHtml(ph) {
    const rows = (ph.check || []).map((c, i) => `<label class="sc-check"><input type="checkbox" id="scPhCheck-${i}" checked> ${esc(c.what)}: ${esc(c.before)} → ${esc(c.after)}</label>`).join("");
    return `<div class="sc-tools"><button type="button" class="btn small" id="scPhCheck" title="Looks again at hairstyles, clothes, colours and make-up available now"${ph.finding ? " disabled" : ""}>Check for closer matches</button>`
      + (ph.checkUndo ? `<button type="button" class="btn small" id="scPhCheckBack">Put back</button>` : "") + `</div>`
      + (rows ? `<div class="sc-phcheck"><p class="hint">Before → after. Untick any to leave as it is.</p>${rows}<div class="sc-tools"><button type="button" class="btn small primary" id="scPhCheckUse">Use the ticked ones</button><button type="button" class="btn small" id="scPhCheckNo">Keep as they are</button></div></div>` : "");
  }
  async function photoColours(cv, L, custom = null, opts = {}) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height;
    const at = (x, y, r) => {
      const x0 = Math.max(0, Math.round(x - r)), y0 = Math.max(0, Math.round(y - r)), w = Math.max(1, Math.min(W - x0, Math.round(2 * r))), h = Math.max(1, Math.min(H - y0, Math.round(2 * r)));
      const d = g.getImageData(x0, y0, w, h).data, s = [0, 0, 0];
      for (let k = 0; k < d.length; k += 4) { s[0] += d[k]; s[1] += d[k + 1]; s[2] += d[k + 2]; }
      return s.map(v => v / (d.length / 4) / 255);
    };
    const P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const lum = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    const skin = [50, 280, 151].map(k => at(...P(k), face * 0.03)).reduce((s, c) => s.map((v, i) => v + c[i] / 3), [0, 0, 0]);
    const top = P(10);
    let hc = at(top[0], top[1] - face * 0.12, face * 0.04), from = "spots", hairLo = null, hairMid = null, skinSeg = null, areas = null;
    try {
      const seg = await segModel(), res = seg.segment(cv), mk = res.categoryMask;
      try {
        const MW = mk.width, MH = mk.height, cls = mk.getAsUint8Array(), px = g.getImageData(0, 0, W, H).data;
        const xs = L.slice(0, 468).map(p => p.x * W), ys = L.slice(0, 468).map(p => p.y * H);
        const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), fw = x1 - x0;
        const pick = (bx0, by0, bx1, by1, want, lo = 0.55, hi = 0.9) => {
          const out = [[], [], []], st = Math.max(1, Math.round((bx1 - bx0) / 90));
          for (let y = Math.max(0, Math.round(by0)); y < Math.min(H, by1); y += st) for (let x = Math.max(0, Math.round(bx0)); x < Math.min(W, bx1); x += st) {
            if (cls[Math.min(MH - 1, Math.floor(y * MH / H)) * MW + Math.min(MW - 1, Math.floor(x * MW / W))] !== want) continue;
            const o = (y * W + x) * 4; out[0].push(px[o]); out[1].push(px[o + 1]); out[2].push(px[o + 2]);
          }
          if (out[0].length < 40) return null;
          // (the lit part, as the eye takes a colour: the 55th to 90th brightest, past shadow and short of shine)
          const ord = out[0].map((_, i) => i).sort((p, q) => (0.2126 * out[0][p] + 0.7152 * out[1][p] + 0.0722 * out[2][p]) - (0.2126 * out[0][q] + 0.7152 * out[1][q] + 0.0722 * out[2][q]));
          const use = ord.slice(Math.floor(ord.length * lo), Math.max(Math.floor(ord.length * lo) + 1, Math.floor(ord.length * hi)));
          return [0, 1, 2].map(c => use.reduce((t, i) => t + out[c][i], 0) / use.length / 255);
        };
        const hr = pick(x0 - 0.6 * fw, y0 - 0.6 * (y1 - y0), x1 + 0.6 * fw, y1 + 0.4 * (y1 - y0), 1);   // (round this head, not someone else's)
        if (hr) { hc = hr; from = "segmenter"; }
        // (0.69, B10 measuring) the hair's darker half, past the shine, and the face's skin as the segmenter finds it
        hairLo = pick(x0 - 0.6 * fw, y0 - 0.6 * (y1 - y0), x1 + 0.6 * fw, y1 + 0.4 * (y1 - y0), 1, 0.2, 0.5);
        // (Phase 4b, item 25) the hair's middle tones, past both shadow and shine
        hairMid = pick(x0 - 0.6 * fw, y0 - 0.6 * (y1 - y0), x1 + 0.6 * fw, y1 + 0.4 * (y1 - y0), 1, PH.hairMidLo ?? HAIR_MID[0], PH.hairMidHi ?? HAIR_MID[1]);
        skinSeg = pick(x0, y0, x1, y1, 3, 0.3, 0.7);
        areas = colourAreas(px, W, H, P, face, L, (x, y) => cls[Math.min(MH - 1, Math.floor(y * MH / H)) * MW + Math.min(MW - 1, Math.floor(x * MW / W))]);
      } finally { mk?.close?.(); res?.close?.(); }
    } catch (e) { console.warn("photo colours: the segmenter", e); }
    const ls = lum(skin);
    let tone = ls > 0.62 ? 1 : ls > 0.47 ? 2 : ls > 0.3 ? 3 : 4;
    let eye = "dkbrown", ec = null;
    if (L.length > 473) {
      const ir = Math.hypot(P(469)[0] - P(471)[0], P(469)[1] - P(471)[1]) / 2;
      ec = [468, 473].map(k => at(...P(k), Math.max(1, ir * 0.45))).reduce((s, c) => s.map((v, i) => v + c[i] / 2), [0, 0, 0]);
      const le = lum(ec), sat = Math.max(...ec) - Math.min(...ec);
      eye = le < 0.12 ? "dkbrown" : ec[2] > ec[0] + 0.03 ? (le > 0.4 ? "ltblue" : "dkblue") : ec[1] > ec[0] && ec[1] > ec[2] ? "green" : sat < 0.06 && le > 0.3 ? "gray" : "dkbrown";
    }
    const [hl, ha, hb] = toLab(hc), hcr = Math.hypot(ha, hb), hh = (Math.atan2(hb, ha) * 180 / Math.PI + 360) % 360;
    let hair = hl < HAIR_LAB.black ? "black" : hcr > HAIR_LAB.redC && (hh < 45 || hh > 300) ? "red" : hl > HAIR_LAB.blondL && hh > 55 && hh < 105 ? "blond" : "brown";
    let grey = hcr < 2.5 && hl > 26;   // (grey: no colour at all; black hair lit by the room keeps a little (the portraits' 2.6-3.3))
    // (0.69, B10 measuring) the whites of the eyes, halfway between each iris and the eye's corners: a white the light
    // falls on, to even the light with
    let white = null;
    if (L.length > 473) {
      const ir = Math.hypot(P(469)[0] - P(471)[0], P(469)[1] - P(471)[1]) / 2;
      const spots = [[468, 33], [468, 133], [473, 362], [473, 263]].map(([c, e]) => { const a = P(c), b = P(e); return at((a[0] + 1.25 * b[0]) / 2.25, (a[1] + 1.25 * b[1]) / 2.25, Math.max(1, ir * 0.25)); });
      white = spots.sort((p, q) => lum(q) - lum(p)).slice(0, 2).reduce((s, c) => s.map((v, i) => v + c[i] / 2), [0, 0, 0]);   // (the two brightest: an eyelid or lashes darken the rest)
    }
    // (0.69, B10) matched to the game's own colours as Studio draws them (the colour exam's means): the hair's darker
    // half, past the shine; the face's skin as the segmenter finds it, evened by the whites of the eyes when they're
    // seen clearly (brighter than the skin and nearly colourless: a smile or an eyelid hides them in most photos)
    const near = (f, C, wl = 0.3) => Object.keys(C).reduce((b, k) => { const c = C[k], d = wl * (f[0] - c[0]) ** 2 + (f[1] - c[1]) ** 2 + (f[2] - c[2]) ** 2; return d < b[1] ? [k, d] : b; }, ["", Infinity])[0];
    const gameCols = PH.gameColours ?? PHOTO_GAME_COLOURS;   // (the bench can set the old rule back, to compare)
    // (Phase 4b, item 25) the hair from its middle tones (HAIR_MID) against the game's read the same way, or from its
    // darker half as before (PH.hairMid, measuring)
    const midHair = (PH.hairMid ?? PHOTO_HAIR_MID) && hairMid, HTAB = midHair ? GAME_HAIR_LAB_MID : GAME_HAIR_LAB;
    let hairC = midHair ? hairMid : hairLo;
    const hairPick = () => { const h = near(toLab(hairC), HTAB); grey = h === "grey"; hair = grey ? near(toLab(hairC), Object.fromEntries(Object.entries(HTAB).filter(([k]) => k !== "grey"))) : h; };
    if (gameCols && hairC) hairPick();
    if ((PH.gameSkin ?? PHOTO_GAME_SKIN) && skinSeg) {   // (off: see PHOTO_GAME_SKIN)
      const lw = white && toLab(white), lk = toLab(skinSeg), even = lw && lw[0] >= lk[0] && Math.hypot(lw[1], lw[2]) <= 10;
      tone = +near(even ? toLab(skinSeg.map((v, i) => v / Math.max(0.05, white[i]) * 0.8)) : lk, even ? GAME_SKIN_LAB_EVEN : GAME_SKIN_LAB);
    }
    // (0.69b) the area reader: skin, eyes and the whites of the eyes read area by area (colourAreas), the light evened
    // by the whites when they're seen clearly, each matched to the game's own as Studio draws them; and each read
    // colour given as a colour code
    const ac = areas && areaColours(areas, opts.ref);
    let litRead = null;
    if (ac?.cast && hairC) {   // (13 Dec 2026: the hair under the same light as the skin, evened the same way; Phase 4b: or by the clicked white or grey)
      const lin = v => v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92, gam = v => { v = Math.max(0, Math.min(1, v)); return v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v; };
      const y = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2], l0 = hairC.slice(0, 3).map(lin), t = l0.map((v, i) => v / ac.cast[i]), k = y(t) > 0 ? y(l0) / y(t) : 1;
      hairC = t.map(v => gam(v * k)).concat(hairC.slice(3));
      if (gameCols) hairPick();
    }
    if (ac) {
      if (ac.skin && (PH.areaSkin ?? PHOTO_AREA_SKIN)) tone = +near(toLab(ac.skin), AREA_SKIN_LAB);
      if ((PH.litTones ?? PHOTO_LIT_TONES) && ac.white) {   // (Phase 4b, item 20: the tones lit like the photo)
        const lt = litTone(await litTones(opts.sex || "f", opts.age === "Elder" ? "Elder" : opts.age || "Adult"), areas, ac.white, ac.byRef ? opts.ref : null);
        if (lt) { tone = lt.tone; litRead = lt; }
      }
      if (ac.eye && (PH.areaEyes ?? PHOTO_AREA_EYES)) eye = ac.irisL < 12 ? "dkbrown" : near(toLab(ac.eye), AREA_EYE_LAB, 1);   // (too dark to tell: dark brown)
    }
    const hex = c => c && "#" + c.slice(0, 3).map(v => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, "0")).join("");
    const codes = ac ? {skin: hex(ac.skin), eye: hex(ac.eye), hair: hex(hairC || hc), evened: ac.evened, ...(ac.byRef ? {ref: true} : {})} : null;
    const r3 = c => c && c.map(v => +v.toFixed(3));
    // (Phase 2, 2.1) a custom skin, eye or hair colour when one is clearly nearer the photo than the game's (custom: the
    // photo Sim's custom table, given by the caller)
    const cus = {};
    if (custom && (PH.customColours ?? PHOTO_CUSTOM_COLOURS)) {
      const sk = ac?.skin && skinLitEnough(toLab(ac.skin)) && customColour(toLab(ac.skin), custom.skin, custom.game?.skin, AREA_SKIN_LAB, "tone", tone);
      if (sk) { cus.skin = sk.id; tone = sk.tone; }
      const ey = ac?.eye && ac.irisL >= 12 && customColour(toLab(ac.eye), custom.eye, custom.game?.eye, AREA_EYE_LAB, "eye", eye);
      if (ey) { cus.eyeg = ey.id; eye = ey.eye; }
      const hr = hairC && !grey && customColour(toLab(hairC), custom.hair, custom.game?.hair, HTAB, "hair", hair);
      if (hr) { cus.hairg = hr.id; hair = hr.hair; }
    }
    const look = {v: 1, ...(ac?.cast ? {cast: ac.cast} : {}),   // (13 Dec 2026: kept with the Sim, for things made to the photo later)
      ...(areas?.skin ? {skin: Object.fromEntries(Object.entries(areas.skin).filter(([, c]) => c && c[3] >= 20).map(([k, c]) => [k, hex(c)]))} : {})};
    return {tone, eye, hair, grey, codes, look, custom: cus,
      raw: {skin: +ls.toFixed(3), hairLab: [hl, hcr, hh].map(v => +v.toFixed(1)), eye: r3(ec), from, skinRgb: r3(skin), hairRgb: r3(hc), white: r3(white), hairLo: r3(hairLo), hairMid: r3(hairMid), hairUsed: r3(hairC), lit: litRead, skinSeg: r3(skinSeg), areas, hairGap: hairC ? +Math.sqrt(Object.values(HTAB).reduce((b, c) => Math.min(b, (toLab(hairC)[0] - c[0]) ** 2 + (toLab(hairC)[1] - c[1]) ** 2 + (toLab(hairC)[2] - c[2]) ** 2), Infinity)).toFixed(1) : null}};
  }
  // (0.69b) The photo's colours area by area, as a colour checker reads a face: the skin in nine areas (forehead,
  // each side of it, under each eye, each cheek, the nose's bridge and the chin), each only where the segmenter
  // finds face skin (cls 3), its darkest quarter (shadow, stubble) and brightest sixth (shine) left out, and the
  // median of the rest; each iris's coloured ring inside the eyelids, the pupil, lashes and the window's reflection
  // left out; the whites of the eyes from the brightest of the eye opening round the iris; and for evening the
  // light, the picture's near-white (each channel's 99.5th percentile) and the background's middle brightness.
  // Colours are sRGB 0-1 (each [r, g, b, pixels used]).
  // (0.69b) The area reader's matching. Light is evened only by the whites of the eyes, and only when they're clearly
  // white (colour within 12 of grey, at least L* 50 and no darker than the skin): the picture's brightest pixels and a
  // colour cast taken alone did worse on real portraits. The skin's areas are combined by their median, any more than
  // 8 L* from it left out (a shadowed side, a fringe, stubble), then averaged. The game's tones and iris colours as
  // Studio draws them, read the same way (the colour exam's means, 240 photo Sims, seed 4242). Measured against the
  // single spots and thresholds it replaces, on a fresh exam (160, seed 777) and hand-labelled portraits: skin tone
  // 43% to 86% and 17 to 22 of 37; eye colour 38% to 96% and 15 to 18 of 23 (light eyes now found). Face judges no
  // worse on the ten tuning portraits (SFace 0.151 to 0.146, FaceNet 0.121 to 0.119) and better on the other 26
  // (0.118 to 0.119, 0.109 to 0.116); the drawn skin's colour gap to the photo 12.23 to 12.12 over 37. Still weak: a
  // camera exposing for a dark face against black reads it lighter (a4 as Light), dim warm light the other way.
  const PHOTO_AREA_SKIN = true, PHOTO_AREA_EYES = true;
  // (13 Dec 2026) PHOTO_SHINE_WB: the light's colour taken from the skin's shine (its brightest 5%) when the photo has
  // no clear whites, and taken out. On 367 Monk photos of 19 people it helped poorly lit ones a little (tone right 30%,
  // not 26%) but made well-lit ones worse (each person's skin varying 14.2 across their photos, not 9.8; the tone's
  // match to their Monk tone 0.29, not 0.37), and the gap between the same face in good and poor light stayed 31. Off.
  const PHOTO_SHINE_WB = false;
  // (Phase 4b, item 21) what a clicked white or grey evens: "hairEyes" (the hair and eyes, by its colour), "cast" (the
  // skin too) or "white" (taken as white, brightness and all)
  const PHOTO_REF_MODE = "hairEyes";
  // (Phase 4b, item 25) hair read from its middle tones (between these brightness fractions, past shadow and shine),
  // matched to the game's four read the same way (GAME_HAIR_LAB_MID: the colour exam's means, 240 drawn Sims, seed 4242).
  // On the held-back exam (seed 777) 223 of 233 right against 222 for the darker half; on 367 Monk photos each person's
  // hair read the same in more of their photos (held-back half: well lit 0.85, not 0.77; poorly lit 0.78, not 0.74)
  const PHOTO_HAIR_MID = true, HAIR_MID = [0.3, 0.7];
  // (Phase 4b, item 22) with several photos, the colours are read from the best lit (its face's brightness, photoQuality's
  // light, 0-255) unless the first is within LEAD_MARGIN of it. Measured on 367 Monk photos (STAGE_LEDGER): the brighter
  // face was the well-lit photo in 95% of a person's mixed pairs; on the held-back half's pairs the tone was right 25%
  // (not 21%) and within one 67% (not 57%)
  const PHOTO_COLOUR_LEAD = true, LEAD_MARGIN = 20;
  const leadScore = q => q ? q.light : -1;
  let GAME_HAIR_LAB_MID = {black: [7.1, 0.2, 0.0], blond: [43.2, 4.2, 23.6], brown: [11.4, 7.0, 7.1], grey: [49.3, 1.7, -0.1], red: [18.7, 22.3, 24.3]};
  const AREA_SKIN_LAB = {1: [72.0, 10.4, 19.7], 2: [64.7, 11.1, 22.1], 3: [57.0, 11.6, 24.6], 4: [37.4, 10.4, 24.3]};
  const AREA_EYE_LAB = {dkblue: [31.5, 3.2, -18.7], dkbrown: [35.0, 9.1, 12.0], gray: [50.0, 0, -6.6], green: [39.1, -24.1, 8.2], ltblue: [43.3, 1.7, -23.6]};
  function areaColours(a, ref = null) {
    const lin = v => v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92, gam = v => { v = Math.max(0, Math.min(1, v)); return v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v; };
    const med = xs => { const s = [...xs].sort((p, q) => p - q); return s[s.length >> 1]; };
    const mid = vs => [0, 1, 2].map(i => med(vs.map(v => v[i])));
    const sk = Object.values(a.skin || {}).filter(v => v && v[3] >= 20);
    let skin = null;
    if (sk.length) {
      const Lm = toLab(mid(sk))[0], keep = sk.filter(v => Math.abs(toLab(v)[0] - Lm) <= 8);
      const k = keep.length ? keep : sk;
      skin = [0, 1, 2].map(i => k.reduce((t, v) => t + v[i], 0) / k.length);
    }
    const sc = (a.sclera || []).filter(v => v && v[3] >= 15);
    let white = sc.length ? mid(sc) : null;
    if (white) { const w = toLab(white); if (Math.hypot(w[1], w[2]) > 12 || w[0] < Math.max(50, sk.length ? toLab(mid(sk))[0] : 0)) white = null; }
    // (Phase 4b, item 21) something white or grey the player clicked in the photo: its colour is the light's colour, so
    // it's taken out of every colour, the brightness kept ("cast"); or, measuring (PH.refMode "white"), it's taken as
    // white and stands for the whites of the eyes, brightness and all
    const clearWhite = white;   // (the whites of the eyes when seen clearly, for the tones lit like the photo)
    let byRef = false;
    if (ref && ref.length >= 3 && Math.max(ref[0], ref[1], ref[2]) > 0.04) {
      byRef = true;
      if ((PH.refMode ?? PHOTO_REF_MODE) === "white") white = ref.slice(0, 3);
    }
    // (13 Dec 2026) with no clear whites, the light's colour from the skin's shine (PH.shineWB, measuring): the shine
    // less the skin's own colour, in linear light, as a colour cast; each channel then divided by it, the brightness kept
    let cast = null;
    const refMode = PH.refMode ?? PHOTO_REF_MODE;
    if (byRef && (refMode === "cast" || refMode === "hairEyes")) {
      const rl = ref.slice(0, 3).map(lin), y = 0.2126 * rl[0] + 0.7152 * rl[1] + 0.0722 * rl[2];
      if (y > 1e-4) cast = rl.map(v => Math.min(2.5, Math.max(0.4, v / y)));
      if (refMode === "cast") white = null;
    } else if (!white && skin && (PH.shineWB ?? PHOTO_SHINE_WB)) {
      const sh = Object.values(a.shine || {}).filter(v => v && v[3] >= 3);
      if (sh.length >= 3) {
        const d = [0, 1, 2].map(i => Math.max(0, med(sh.map(v => lin(v[i]))) - lin(skin[i])));
        const m = (d[0] + d[1] + d[2]) / 3;
        if (m > 0.01) {
          const c0 = d.map(v => v / m), k = PH.shineK ?? 1;
          cast = c0.map(v => 1 + k * (Math.min(1.6, Math.max(0.6, v)) - 1));
        }
      }
    }
    const even = (c, useWhite = true) => c && (white && useWhite ? c.map((v, i) => gam(lin(v) / Math.max(1e-3, lin(white[i])) * lin(0.8)))
      : cast ? (() => { const y0 = 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]), t = c.map((v, i) => lin(v) / cast[i]), y1 = 0.2126 * t[0] + 0.7152 * t[1] + 0.0722 * t[2];
          return t.map(v => gam(v * (y1 > 0 ? y0 / y1 : 1))); })() : c);
    const ir = (a.iris || []).filter(v => v && v[3] >= 15), iris = ir.length ? mid(ir) : null;
    const hairEyes = byRef && refMode === "hairEyes";   // (the skin read as without it: by the whites of the eyes, if seen; the eyes by the clicked colour)
    return {skin: hairEyes ? (white ? even(skin) : skin) : even(skin), eye: hairEyes ? even(iris, false) : even(iris), irisL: iris ? toLab(iris)[0] : null, evened: !!white && !byRef, byRef, white: clearWhite, cast: cast && cast.map(v => +v.toFixed(3))};
  }
  // (0.70, B7) Make-up's places on a face, read as colourAreas reads skin: the lips (inside their outline, outside the
  // mouth's opening), each upper eyelid (between the lid's line and halfway to the brow) and each cheek's apple, each
  // as its CIE L*a*b* difference from the forehead's and nose's skin, so the light and the camera mostly cancel out.
  const LIP_OUT = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146];
  const LIP_IN = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95];
  const LIDS = [[[33, 246, 161, 160, 159, 158, 157, 173, 133], [46, 53, 52, 65, 55]], [[263, 466, 388, 387, 386, 385, 384, 398, 362], [276, 283, 282, 295, 285]]];
  function makeupColours(cv, L) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, px = g.getImageData(0, 0, W, H).data;
    const P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const inside = (poly, x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
    const lumOf = o => 0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2];
    const take = (poly, keep, lo, hi) => {   // (pixels inside poly that keep() takes, a slice by brightness, each channel's median)
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]), os = [], st = Math.max(1, Math.round((Math.max(...xs) - Math.min(...xs)) / 60));
      for (let y = Math.max(0, Math.floor(Math.min(...ys))); y <= Math.min(H - 1, Math.ceil(Math.max(...ys))); y += st)
        for (let x = Math.max(0, Math.floor(Math.min(...xs))); x <= Math.min(W - 1, Math.ceil(Math.max(...xs))); x += st)
          if (inside(poly, x, y) && keep(x, y)) os.push((y * W + x) * 4);
      if (os.length < 8) return null;
      os.sort((p, q) => lumOf(p) - lumOf(q));
      const use = os.slice(Math.floor(os.length * lo), Math.max(Math.floor(os.length * lo) + 1, Math.floor(os.length * hi)));
      return [0, 1, 2].map(c => { const v = use.map(o => px[o + c]).sort((a, b) => a - b); return v[v.length >> 1] / 255; });
    };
    const disc = (k, r) => { const [cx, cy] = P(k); return [...Array(16)].map((_, i) => [cx + r * Math.cos(i * Math.PI / 8), cy + r * Math.sin(i * Math.PI / 8)]); };
    const mean = cs => { const v = cs.filter(Boolean); return v.length ? [0, 1, 2].map(i => v.reduce((t, c) => t + c[i], 0) / v.length) : null; };
    const skin = mean([151, 108, 337, 197].map(k => take(disc(k, face * 0.045), () => true, 0.25, 0.83)));
    const inner = LIP_IN.map(P);
    const lips = take(LIP_OUT.map(P), (x, y) => !inside(inner, x, y), 0.15, 0.85);
    const lids = mean(LIDS.map(([lid, brow]) => { const a = lid.map(P), b = brow.map(P);
      const mid = b.map((q, i) => { const p = a[Math.round(i * (a.length - 1) / (b.length - 1))]; return [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; });
      return take(a.concat(mid.reverse()), () => true, 0.3, 0.9); }));
    const cheeks = mean([205, 425].map(k => take(disc(k, face * 0.05), () => true, 0.25, 0.83)));
    if (!skin) return null;
    const ls = toLab(skin), off = c => c && toLab(c).map((v, i) => +(v - ls[i]).toFixed(2));
    // (0.70, B9) Facial hair: the moustache's place (between the nose's base and the upper lip), the chin and each
    // side of the jaw below the mouth's corners, each as its colour offset from the skin plus how speckled it is (the
    // spread of lightness between its 20th and 80th percentiles, less the skin's own), which is what stubble shows.
    const spread = (poly, keep = () => true) => {
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]), v = [], st = Math.max(1, Math.round((Math.max(...xs) - Math.min(...xs)) / 60));
      for (let y = Math.max(0, Math.floor(Math.min(...ys))); y <= Math.min(H - 1, Math.ceil(Math.max(...ys))); y += st)
        for (let x = Math.max(0, Math.floor(Math.min(...xs))); x <= Math.min(W - 1, Math.ceil(Math.max(...xs))); x += st)
          if (inside(poly, x, y) && keep(x, y)) v.push(lumOf((y * W + x) * 4) / 255);
      if (v.length < 8) return null;
      v.sort((p, q) => p - q);
      return v[Math.floor(v.length * 0.8)] - v[Math.floor(v.length * 0.2)];
    };
    const mid = (a, b, t = 0.5) => [P(a)[0] + (P(b)[0] - P(a)[0]) * t, P(a)[1] + (P(b)[1] - P(a)[1]) * t];
    const discAt = (c, r) => [...Array(16)].map((_, i) => [c[0] + r * Math.cos(i * Math.PI / 8), c[1] + r * Math.sin(i * Math.PI / 8)]);
    const sk = [151, 108, 337, 197].map(k => spread(disc(k, face * 0.045))).filter(v => v != null), skSpread = sk.length ? sk.reduce((t, v) => t + v, 0) / sk.length : 0;
    const area = polys => { const c = mean(polys.map(q => take(q, () => true, 0.15, 0.85))), sp = polys.map(q => spread(q)).filter(v => v != null);
      return c && sp.length ? off(c).concat(+(100 * (sp.reduce((t, v) => t + v, 0) / sp.length - skSpread)).toFixed(2)) : null; };
    const MOUSTACHE = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 327, 326, 2, 97, 98];
    const upper = area([MOUSTACHE.map(P)]);
    const chin = area([discAt(mid(17, 152, 0.55), face * 0.06)]);
    const jaw = area([discAt(mid(61, 136, 0.55), face * 0.05), discAt(mid(291, 365, 0.55), face * 0.05)]);
    return {skin: ls.map(v => +v.toFixed(2)), lips: off(lips), lids: off(lids), cheeks: off(cheeks), upper, chin, jaw};
  }
  // (0.70, B7) The lipstick suggestion. The lips' offset from the skin is compared with the line bare lips follow
  // against skin lightness in real photos (makeup.json's bare.line, 37 bare portraits); what's left is matched with
  // each lipstick's drawn change from bare lips at the nearest skin tone (its seen offsets, from StudioBench.makeupSeen),
  // lightness counted at a quarter. Suggested only when it's clearly not bare (1.5 of the line's spread) and the item
  // explains it well (10 L*a*b* units closer than none), and only for a woman of teen age or older, as the player set.
  // Fitted 9 Dec on 37 bare portraits and 23 with make-up (d1-d25): no bare photo given lipstick, 12 of 17 with a
  // coloured lipstick given one, none of the 6 with nude or pale lips. Eyeshadow and blush gave no clean signal (shadow
  // from the brow and the photo's light outweighed them), so they and eyeliner stay menu only.
  const PHOTO_MAKEUP_SUGGEST = true;
  function suggestLipstick(m, sex, age) {
    const T = MAKEUP?.lipstick, line = T?.bare?.line;
    if (!(PH.makeupSuggest ?? PHOTO_MAKEUP_SUGGEST) || !m?.lips || !line || sex !== "f" || !["Teen", "Adult", "Elder"].includes(age)) return null;
    const L = m.skin[0], d = [0, 1, 2].map(i => m.lips[i] - (line[i][0] + line[i][1] * L));
    const z = Math.sqrt(d.reduce((t, v, i) => t + (v / line[i][2]) ** 2, 0) / 3);
    const tone = L > 68 ? "1" : L > 60 ? "2" : L > 47 ? "3" : "4", ag = age.toLowerCase();
    const far = q => Math.sqrt(0.25 * (d[0] - q[0]) ** 2 + (d[1] - q[1]) ** 2 + (d[2] - q[2]) ** 2);
    let best = null, bd = Infinity;
    for (const it of T.items) if (it.seen?.[tone] && it.ages.includes(ag)) { const f = far(it.seen[tone]); if (f < bd) { bd = f; best = it; } }
    return best && z > 1.5 && far([0, 0, 0]) - bd > 10 ? best.tex : null;
  }
  // (0.70, B9) The facial hair suggestion, by colour round the mouth and jaw (the face recogniser's guess of 0.63 was
  // dropped when the second judge disagreed). The moustache's place, the chin and the jaw (makeupColours) less the
  // median of 13 clean-shaven men's photos, against each choice's drawn change at the photo's skin tone and any hair
  // colour (the beard's own colour then follows the hair picked), lightness counted at a quarter; None wins unless
  // a choice is 5 units closer. Fitted 9 Dec on 63 labelled men (e1-e46 and the a/b/c set): none of the 13
  // clean-shaven given facial hair, 32 of 50 with facial hair given some (full beards often as full stubble; dark
  // beards on dark skin are missed more often, and then nothing is suggested). Men of adult age or older only, as the
  // game's facial hair is.
  // (Phase 4b, item 8) The brows: each brow laid on a grid along its own landmarks (24 steps from the inner end to the
  // outer, 12 across, from 0.16 of the eye span above its middle line to 0.14 below), each cell's darkness against the
  // skin above and below it, both brows together, less their mean and scaled to length one, so a thick or thin, arched
  // or straight brow is told apart whatever the light or the size of the photo. The game's three brows are drawn on the
  // photo Sim (their own face, tone and hair colour) and the one most like the photo's (correlation) is chosen. Measured
  // on drawn Sims with random faces, tones, hair colours and sexes, the brows drawn on a plain face as the choices: right
  // 34 of 45 (seed 4242) and 35 of 45 (777), against 15 of 45 for Combed every time (STAGE_LEDGER). rgb: the brow's own
  // colour, from its darkest third, for a brow made in it.
  const PHOTO_BROW_PICK = true;
  const BROW_LINES = [[[107, 66, 105, 63, 70], [55, 65, 52, 53, 46]], [[336, 296, 334, 293, 300], [285, 295, 282, 283, 276]]];
  function browPatch(cv, L, NU = 24, NV = 12) {
    const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data;
    const P = q => [L[q].x * W, L[q].y * H], span = Math.hypot(P(33)[0] - P(263)[0], P(33)[1] - P(263)[1]);
    if (!(span > 8)) return null;
    const at = (x, y) => 4 * (Math.max(0, Math.min(H - 1, Math.round(y))) * W + Math.max(0, Math.min(W - 1, Math.round(x))));
    const lum = o => 0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2];
    const out = [], cells = [];
    for (const [up, low] of BROW_LINES) {
      const pu = up.map(P), pl = low.map(P);
      const along = (pts, u) => { const f = u * (pts.length - 1), i = Math.min(pts.length - 2, Math.floor(f)), t = f - i; return [pts[i][0] + t * (pts[i + 1][0] - pts[i][0]), pts[i][1] + t * (pts[i + 1][1] - pts[i][1])]; };
      const rows = [], edge = [];
      for (let a = 0; a < NU; a++) {
        const u = (a + 0.5) / NU, U = along(pu, u), D = along(pl, u), c = [(U[0] + D[0]) / 2, (U[1] + D[1]) / 2], col = [];
        for (let b = 0; b < NV; b++) { const o = at(c[0], c[1] + (-0.16 + 0.30 * (b + 0.5) / NV) * span); col.push([lum(o), o]); }
        edge.push(col[0][0], col[NV - 1][0]); rows.push(col);
      }
      edge.sort((p, q) => p - q);
      const skin = edge[Math.floor(edge.length * 0.75)] || 1;
      for (const col of rows) for (const [v, o] of col) { const d = Math.max(0, (skin - v) / skin); out.push(d); cells.push([d, o]); }
    }
    const m = out.reduce((t, v) => t + v, 0) / out.length, z = out.map(v => v - m), nz = Math.sqrt(z.reduce((t, v) => t + v * v, 0)) || 1;
    cells.sort((p, q) => q[0] - p[0]);
    const dark = cells.slice(0, Math.max(1, Math.floor(cells.length / 3))), rgb = [0, 1, 2].map(i => dark.reduce((t, [, o]) => t + px[o + i], 0) / dark.length / 255);
    return {z: z.map(v => v / nz), mass: m, rgb};
  }
  async function photoBrow(ph) {
    const sp = ph.spec, mine = ph.L && browPatch(ph.src, ph.L);
    if (!sp || !mine) return null;
    const fm = await faceModelOnce(), scores = {};
    for (const [b] of BROWS) {
      const spec = {name: "", sex: sp.sex, fit: sp.fit || {}, tone: sp.tone, eye: sp.eye, brow: b, hair: sp.hair, v: 2};
      const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene?.hood || "")}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(spec))}`);
      if (!got?.face) return null;
      const h = await drawHead(got.face, 512, {asSeen: true}), L = fm.detect(h.cv).faceLandmarks?.[0], p = L && browPatch(h.cv, L);
      if (!p) return null;
      scores[b] = +p.z.reduce((t, v, i) => t + v * mine.z[i], 0).toFixed(4);
    }
    const brow = Object.entries(scores).sort((p, q) => q[1] - p[1])[0][0];
    return {brow, scores, rgb: mine.rgb.map(v => +v.toFixed(3))};
  }
  const PHOTO_BEARD_SUGGEST = true;
  function suggestBeard(m, sex, age) {
    const T = BEARD_SEEN;
    if (!(PH.beardSuggest ?? PHOTO_BEARD_SUGGEST) || !T?.bare || sex !== "m" || !["Adult", "Elder"].includes(age) || !T.areas.every(r => m?.[r])) return "";
    const f = T.areas.flatMap(r => m[r]), d = f.map((v, i) => v - T.bare[i]), tone = m.skin[0] > 68 ? 1 : m.skin[0] > 60 ? 2 : m.skin[0] > 47 ? 3 : 4;
    const far = q => Math.sqrt(d.reduce((t, v, i) => t + (i % 4 === 0 ? 0.25 : 1) * (v - q[i]) ** 2, 0));
    let best = "", bd = far(d.map(() => 0)) - 5;
    for (const [b, tab] of Object.entries(T.seen)) for (const [k, q] of Object.entries(tab)) if (k.startsWith(tone + "|")) { const x = far(q); if (x < bd) { bd = x; best = b; } }
    return best;
  }
  // (0.70c, B8) What glasses leave in a photo: edges across the nose's bridge (the glasses' bridge), in the band round
  // each eye below and beside it (the rims; above it the brow has edges of its own), and how dark the eyes are against
  // the skin (sunglasses). Edge strength is the mean Sobel gradient of lightness (0-255 a pixel), each as a ratio to
  // the forehead's own, so skin texture and sharpness mostly cancel.
  function glassesReading(cv, L, seg = null) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, px = g.getImageData(0, 0, W, H).data;
    const P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const lum = (x, y) => { const o = (Math.min(H - 1, Math.max(0, y)) * W + Math.min(W - 1, Math.max(0, x))) * 4; return 0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2]; };
    const grad = (x, y) => { const gx = lum(x + 1, y - 1) + 2 * lum(x + 1, y) + lum(x + 1, y + 1) - lum(x - 1, y - 1) - 2 * lum(x - 1, y) - lum(x - 1, y + 1);
      const gy = lum(x - 1, y + 1) + 2 * lum(x, y + 1) + lum(x + 1, y + 1) - lum(x - 1, y - 1) - 2 * lum(x, y - 1) - lum(x + 1, y - 1); return Math.hypot(gx, gy) / 4; };
    const st = Math.max(1, Math.round(face / 160));
    const over = (keep, x0, y0, x1, y1, f) => { let t = 0, n = 0;
      for (let y = Math.max(1, Math.floor(y0)); y <= Math.min(H - 2, Math.ceil(y1)); y += st) for (let x = Math.max(1, Math.floor(x0)); x <= Math.min(W - 2, Math.ceil(x1)); x += st)
        if (keep(x, y)) { t += f(x, y); n++; }
      return n > 6 ? t / n : null; };
    const disc = (c, r) => (x, y) => (x - c[0]) ** 2 + (y - c[1]) ** 2 <= r * r;
    const fh = P(151), fr = face * 0.06, skinG = over(disc(fh, fr), fh[0] - fr, fh[1] - fr, fh[0] + fr, fh[1] + fr, grad);
    const skinL = over(disc(fh, fr), fh[0] - fr, fh[1] - fr, fh[0] + fr, fh[1] + fr, lum);
    if (!skinG || skinL == null) return null;
    // (the bridge: between the inner eye corners, from the brows' inner ends down to the top of the nose's bridge)
    const ia = P(133), ib = P(362), top = (P(55)[1] + P(285)[1]) / 2, bot = P(6)[1], mx0 = ia[0] + (ib[0] - ia[0]) * 0.2, mx1 = ia[0] + (ib[0] - ia[0]) * 0.8;
    const bridge = over(() => true, Math.min(mx0, mx1), Math.min(top, bot), Math.max(mx0, mx1), Math.max(top, bot), grad);
    const eye = (outline, c) => { const pts = outline.map(P), cx = pts.reduce((t, p) => t + p[0], 0) / pts.length, cy = pts.reduce((t, p) => t + p[1], 0) / pts.length;
      const w = Math.max(...pts.map(p => Math.abs(p[0] - cx))), h = Math.max(...pts.map(p => Math.abs(p[1] - cy)), w * 0.35);
      const ring = (a, b) => (x, y) => { const e = ((x - cx) / w) ** 2 + ((y - cy) / h) ** 2; return e >= a * a && e <= b * b; };
      const low = over((x, y) => y > cy + h * 0.8 && ring(1.4, 2.6)(x, y), cx - 2.6 * w, cy, cx + 2.6 * w, cy + 2.6 * h * 1.6, grad);
      const out = over((x, y) => Math.abs(x - cx) > w * 1.05 && Math.sign(x - cx) === c && Math.abs(y - cy) < h * 1.6, cx + c * w * 1.05 - (c < 0 ? w * 0.45 : 0), cy - h * 1.6, cx + c * w * 1.05 + (c > 0 ? w * 0.45 : 0), cy + h * 1.6, grad);
      const dark = over(ring(0, 0.9), cx - w, cy - h, cx + w, cy + h, lum);
      return {low, out, dark}; };
    const le = eye(EYE_RIM[0][1], -1), re = eye(EYE_RIM[1][1], 1);
    const avg = (a, b) => a == null ? b : b == null ? a : (a + b) / 2, r2 = v => v == null ? null : +(v / skinG).toFixed(3);
    const res = {bridge: r2(bridge), low: r2(avg(le.low, re.low)), out: r2(avg(le.out, re.out)), dark: +((avg(le.dark, re.dark) - skinL) / 255).toFixed(3), skinG: +skinG.toFixed(2)};
    if (seg) {   // (the segmenter's own answer: its class 5 is "other", which takes in glasses; shares of each zone)
      const {cls, MW, MH} = seg, kind = (x, y) => cls[Math.min(MH - 1, Math.floor(y * MH / H)) * MW + Math.min(MW - 1, Math.floor(x * MW / W))];
      const share = (keep, x0, y0, x1, y1, want) => over(keep, x0, y0, x1, y1, (x, y) => want(kind(x, y)) ? 1 : 0);
      res.segBridge = share(() => true, Math.min(mx0, mx1), Math.min(top, bot), Math.max(mx0, mx1), Math.max(top, bot), c => c === 5);
      const ringShare = (outline, want) => { const pts = outline.map(P), cx = pts.reduce((t, p) => t + p[0], 0) / pts.length, cy = pts.reduce((t, p) => t + p[1], 0) / pts.length;
        const w = Math.max(...pts.map(p => Math.abs(p[0] - cx))), h = Math.max(...pts.map(p => Math.abs(p[1] - cy)), w * 0.35);
        return share((x, y) => { const e = ((x - cx) / w) ** 2 + ((y - cy) / h) ** 2; return e <= 2.4 * 2.4; }, cx - 2.4 * w, cy - 2.4 * h, cx + 2.4 * w, cy + 2.4 * h, want); };
      res.segEyes = avg(ringShare(EYE_RIM[0][1], c => c === 5), ringShare(EYE_RIM[1][1], c => c === 5));
      res.segEyesNotSkin = avg(ringShare(EYE_RIM[0][1], c => c !== 3), ringShare(EYE_RIM[1][1], c => c !== 3));
      for (const k of ["segBridge", "segEyes", "segEyesNotSkin"]) if (res[k] != null) res[k] = +res[k].toFixed(3);
    }
    return res;
  }
  const SKIN_AREAS = {forehead: 151, foreheadL: 108, foreheadR: 337, underL: 117, underR: 346, cheekL: 205, cheekR: 425, nose: 197, chin: 199};
  const EYE_RIM = [[468, [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]],
                   [473, [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]]];
  function colourAreas(px, W, H, P, face, L, cls) {
    const lumOf = o => 0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2];
    const med = a => { const s = Float32Array.from(a).sort(); return s.length ? s[s.length >> 1] : 0; };
    const gather = (cx, cy, r, keep, lo, hi, fine = 14) => {   // (pixels in a disc that keep() accepts, a slice of them by brightness, each channel's median)
      const os = [], st = Math.max(1, Math.round(r / fine));
      for (let y = Math.max(0, Math.round(cy - r)); y <= Math.min(H - 1, Math.round(cy + r)); y += st)
        for (let x = Math.max(0, Math.round(cx - r)); x <= Math.min(W - 1, Math.round(cx + r)); x += st)
          if ((x - cx) ** 2 + (y - cy) ** 2 <= r * r && keep(x, y)) os.push((y * W + x) * 4);
      if (os.length < 10) return null;
      os.sort((p, q) => lumOf(p) - lumOf(q));
      const use = os.slice(Math.floor(os.length * lo), Math.max(Math.floor(os.length * lo) + 1, Math.floor(os.length * hi)));
      return [0, 1, 2].map(c => +(med(use.map(o => px[o + c])) / 255).toFixed(4)).concat(use.length);
    };
    const r = face * 0.045, skin = {};
    for (const [nm, k] of Object.entries(SKIN_AREAS)) skin[nm] = gather(...P(k), r, cls ? (x, y) => cls(x, y) === 3 : () => true, 0.25, 0.83);
    // (13 Dec 2026) the skin's shine: each area's brightest twentieth, where the light reflects off the skin in its own
    // colour (the light's colour is the shine less the skin's own)
    const shine = {};
    for (const [nm, k] of Object.entries(SKIN_AREAS)) shine[nm] = gather(...P(k), r, cls ? (x, y) => cls(x, y) === 3 : () => true, 0.95, 1);
    const inside = (poly, x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
    const iris = [], sclera = [];
    if (L.length > 477) for (const [c, rim] of EYE_RIM) {
      const poly = rim.map(P), [cx, cy] = P(c), ir = Math.hypot(...[0, 1].map(i => P(c + 1)[i] - P(c + 3)[i])) / 2;
      iris.push(gather(cx, cy, ir * 0.9, (x, y) => (x - cx) ** 2 + (y - cy) ** 2 >= (ir * 0.4) ** 2 && inside(poly, x, y), 0.2, 0.9));
      sclera.push(gather(cx, cy, ir * 3.2, (x, y) => (x - cx) ** 2 + (y - cy) ** 2 >= (ir * 1.1) ** 2 && inside(poly, x, y), 0.65, 0.97, 60));
    }
    const wp = [0, 1, 2].map(c => { const h = new Uint32Array(256); let n = 0; for (let o = 0; o < px.length; o += 16) { h[px[o + c]]++; n++; }
      let s = 0; for (let v = 255; v >= 0; v--) { s += h[v]; if (s >= n * 0.005) return +(v / 255).toFixed(4); } return 1; });
    let bg = null;
    if (cls) { const ys = []; for (let y = 0; y < H; y += 6) for (let x = 0; x < W; x += 6) if (cls(x, y) === 0) ys.push(lumOf((y * W + x) * 4)); if (ys.length > 50) bg = +(med(ys) / 255).toFixed(4); }
    return {skin, iris, sclera, wp, bg, shine};
  }
  const HAIR_LAB = {black: 22, redC: 25, blondL: 55};
  // (Phase 4b, item 20) The skin tone matched under the photo's own light. The game's four tones are drawn on the
  // average face (cached per sex and age) lit from straight ahead and from either side, each read area by area as the
  // photo is (colourAreas), and the whites of the eyes with them. The photo's light (its colour and brightness) is taken
  // from the whites of the eyes when they're seen clearly, with the colour from a clicked white or grey when there is
  // one; each tone and side is lit by it and compared with the photo area by area (CIE76), and the nearest wins.
  // Without a clear reference the light can't be told from the skin, so the area reader's pick stands.
  const PHOTO_LIT_TONES = false;
  const LIT_SIDES = [-0.6, 0, 0.6];
  const LIT = new Map();
  async function litTones(sex, age) {
    const k = `${S.scene?.hood || ""}|${sex}|${age}`;
    if (LIT.has(k)) return LIT.get(k);
    const job = (async () => {
      const out = {};
      let L = null;
      for (const tone of [1, 2, 3, 4]) {
        const spec = {name: "", sex, fit: {}, tone, eye: "gray", brow: "combed", hair: "brown", v: 2};
        const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene?.hood || "")}${age && age !== "Adult" ? "&age=" + encodeURIComponent(age) : ""}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
        if (!got?.face) return null;
        out[tone] = {};
        for (const sx of LIT_SIDES) {
          const dir = M.unit([sx, 0.8, 0.35]), h = await drawHead(got.face, 512, {asSeen: true, light: {dir, key: [0.6, 0.6, 0.6], amb: [0.45, 0.45, 0.45]}});
          if (!L) { L = (await faceModelOnce()).detect(h.cv).faceLandmarks?.[0]; if (!L) return null; }
          const g = h.cv.getContext("2d"), W = h.cv.width, H = h.cv.height, px = g.getImageData(0, 0, W, H).data;
          const P = q => [L[q].x * W, L[q].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
          const a = colourAreas(px, W, H, P, face, L, (x, y) => { const o = 4 * (y * W + x); return px[o] === 150 && px[o + 1] === 150 && px[o + 2] === 150 ? 0 : 3; });
          const sc = (a.sclera || []).filter(Boolean);
          out[tone][sx] = {skin: a.skin, white: sc.length ? [0, 1, 2].map(i => sc.reduce((t, v) => t + v[i], 0) / sc.length) : null};
        }
      }
      return out;
    })().catch(e => { console.warn("lit tones:", e); return null; });
    LIT.set(k, job);
    const t = await job;
    if (!t) LIT.delete(k);
    return t;
  }
  function litTone(lit, areas, white, ref) {
    if (!lit || !areas?.skin || !white) return null;
    const lin = v => v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92, gam = v => { v = Math.max(0, Math.min(1, v)); return v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v; };
    const Y = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    let best = null;
    for (const [tone, sides] of Object.entries(lit)) for (const [sx, d] of Object.entries(sides)) {
      if (!d.white) continue;
      const pw = white.slice(0, 3).map(lin), dw = d.white.slice(0, 3).map(lin);
      let gain = pw.map((v, i) => v / Math.max(1e-4, dw[i]));
      if (ref) {   // (the colour from the clicked white or grey, the brightness from the whites of the eyes)
        const rl = ref.slice(0, 3).map(lin), k = Y(gain) / Math.max(1e-4, Y(rl));
        gain = rl.map(v => v * k);
      }
      let sum = 0, n = 0;
      for (const [nm, pa] of Object.entries(areas.skin)) {
        const da = d.skin?.[nm];
        if (!pa || !da || pa[3] < 20) continue;
        const pred = da.slice(0, 3).map((v, i) => gam(lin(v) * gain[i])), a = toLab(pa), b = toLab(pred);
        sum += Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); n++;
      }
      if (n >= 3 && (!best || sum / n < best.gap)) best = {tone: +tone, side: +sx, gap: +(sum / n).toFixed(2)};
    }
    return best;
  }
  // (0.69, B10) The game's hair colours and skin tones as Studio's face view draws them, in CIE L*a*b*: the means of the
  // colour exam (StudioBench.colours, 240 photo Sims of known colours under changed light, seed 4242), hair from its
  // darker half, past the shine. Hair against the thresholds above: right 93% of the time on a fresh exam (30%), 23 of
  // 32 labelled portraits (18), grey hair found 6 times in 8 (2); both face judges no worse.
  // PHOTO_GAME_SKIN (superseded by the area reader below), the same for skin tone (the segmenter's face skin, evened by the whites of the eyes when they're
  // seen clearly), stays off: 77% on the exam (43%) and 20 of 37 portraits (17), but the drawn Sim's skin came further
  // from the photo's (colour gap 12.2 to 13.2 over 37 portraits) and it read a deep-skinned boy as Light. Eyes keep the
  // old rule too: the exam's means did worse on real eyes.
  const PHOTO_GAME_COLOURS = true, PHOTO_GAME_SKIN = false;
  const GAME_HAIR_LAB = {black: [5.6, 0.1, 0], blond: [39.2, 4.1, 22.2], brown: [9.6, 6.4, 6.3], grey: [44.4, 1.9, 1.0], red: [16.2, 20.5, 21.5]};
  const GAME_SKIN_LAB = {1: [56.1, 13.4, 20.5], 2: [50.4, 12.7, 22.1], 3: [41.9, 12.4, 23.7], 4: [26.2, 11.6, 23.6]};
  const GAME_SKIN_LAB_EVEN = {1: [66.8, 13.7, 22.5], 2: [62.2, 14.8, 26.2], 3: [50.9, 14.0, 28.0], 4: [32.5, 14.2, 27.9]};
  const PHOTO_AGES = ["Child", "Teen", "Adult", "Elder"];   // (0.67, B11: the ages a photo can show; young adults use the adult head)
  // (B11 exam: children and teens fit closer on their own age's head; elders closer on the adult head, so an elder's
  // photo is fitted as an adult's, with the adult averages, and only drawn and saved as an elder)
  const photoFitAge = ph => ph.age === "Elder" ? "Adult" : ph.age;
  // (0.67, B14) the owner's second round of choices (144 answers): the carried face (the average person taken off, what's
  // left scaled to how much real Sims vary) beat the average Sim 14 to 8, few strong features 14 to 10, Sims style 16
  // to 8, and in line-ups its Sim was picked out 6 times in 10 (2 by chance); today's literal copy came last. So it's
  // the default for adults (the averages are the adult head's). The automatic likeness search chases the face judges,
  // which agree with people's choices no more often than chance (B12), so it no longer runs by itself; the Find a
  // closer likeness button still does. The bench sets these to measure the others.
  // (0.67, B1) the photo's expression is read and taken off before the fit, at full strength: on 16 game Sims drawn
  // laughing it brought all 16 closer to their neutral face (8.33 to 6.62 mm a point), smiling 13 of 16 (6.44 to 6.13),
  // and neutral faces stayed as they were (5.34 to 5.32). Counting the smiling points for less did nothing.
  const PHOTO_DISTINCT = true, PHOTO_CARRY = true, PHOTO_AUTO_SEARCH = false, PHOTO_EXPR = 1, PHOTO_SEARCH_HOLD = 1;
  // (0.71, B4) the Sims-style face: the carried face with what's distinct about them made stronger, as the game's
  // artists made Rod Humble (7 mm from the plain head, against real Sims' typical 4.6). Gain 1.5, between the
  // carried face (people's choice in round 2) and gain 2 (which lost to it 8 to 16 on likeness). Round 4 of people's
  // choices kept it (9 Dec: gain 1.5 beat gain 2 14 to 3 as the better Sims 2 version of the person).
  const SIMS_STYLE = {gain: 1.5};
  const PHOTO_HAIR_SHAPE = false;   // (0.67, D3: the hairstyle made to the photo; measuring until the exam and people's choices decide)
  async function photoSims(again = false) {
    if (!PH.sims || again) { const got = await api("/api/studio/photosims"); PH.sims = got.sims || []; }
    return PH.sims;
  }
  async function addPhoto(id) {
    const ps = (await photoSims()).find(x => x.id === id) || (await photoSims(true)).find(x => x.id === id);   // (B: one made since the list was read, e.g. from Babies)
    if (!ps) { toast("Couldn't add that photo Sim: it isn't there any more. Try again.", true); return false; }   // (Part 7 review: true only when they were added)
    if (S.scene.sims.length >= 64) { toast("Couldn't add them: a scene holds up to 64 Sims. Remove one and try again.", true); return false; }
    if (!await change(["sims"], async () => {
      const rec = {guid: id, name: ps.name, stance: "", with: "", expr: "", hands: "", seat: null, place: freeSpot(), pose: null, hidden: false, locked: false, photo: id};   // (0.74: drawn at their own age, the photo's: loadPhoto)
      S.scene.sims.push(rec); S.actors.push(newActor(rec));
      selectNew(["s" + (S.scene.sims.length - 1)]);
      await refresh();
    })) return false;
    if (S.scene.sims.length === 1) { render(); fit(); }
    sideAndTop();
    return true;
  }
  async function loadPhoto(a) {
    const r = a.rec;
    try {
      const ps = (await photoSims()).find(x => x.id === r.photo), own = PHOTO_AGES.includes(ps?.age) ? ps.age : "Adult";   // (0.74: their own age is the photo's)
      if (r.age === own) r.age = "";   // (scenes from 0.67-0.73 kept the photo's age as a change of age)
      const q = new URLSearchParams({hood: S.scene.hood, id: r.photo, outfit: r.outfit || "everyday", oseed: r.oseed || 0, age: r.age || own});
      if (r.stance && !/^(c-|o-|u-)/.test(r.stance)) q.set("stance", r.stance);
      try { await ready3d(); } catch (e) { throw new Error(e.message || "the game's 3D files aren't read yet"); }
      const wq = wearQuery(r), ck = `photo|${q}${wq}`, got = stageCache.get(ck) || await api(`/api/studio/photo/face.json?${q}${wq}`);
      if (got?.error) throw new Error(got.error);
      if (!got?.face?.studio) throw new Error("its skeleton couldn't be read");
      stageCache.delete(ck); stageCache.set(ck, got);
      if (got.portrait?.lights?.length) F3D_LOOK = got.portrait;
      if (got.expressions && Object.keys(got.expressions).length) S.expressions = got.expressions;
      a.sim = {guid: r.guid, first: ps?.name || r.name || "A photo Sim", last: "", age: own, gender: ps?.sex === "m" ? "Male" : "Female", photo: true};
      r.name = a.sim.first;
      a.stage = got.face; a.start = got.face.studio; a.sk = M.skeleton(a.start); a.start0 = M.skeleton(a.start); a.loaded = loadKey(r);
      applyPending(a);
    } catch (e) {
      const w = why(e);
      a.err = `Couldn't put ${r.name || "this photo Sim"} in the scene: ${w}.${/isn.t there any more/.test(w) ? " They were removed from My photo Sims." : " Try again."}`;
    }
    a.busy = false;
  }
  // the dialog: a photo, then the face fitted to it beside it, its colours and sliders to change, then Save
  // (0.73b) a photo Sim into the game as a saved Sim (Create-a-Family's Sim Bin), on the player's click, and Undo
  async function photoGameState(ph) {
    let got = {};
    try { got = await api(`/api/studio/photosim/ingame?hood=${encodeURIComponent(S.scene.hood || "")}`); }
    catch (er) { got = {error: `Couldn't check what's in the game: ${why(er)}. Try again.`}; }
    ph.game = {...(ph.game || {}), recs: (got.sims || []).filter(r => r.tag === ph.id), err: got.error || ""};
  }
  // (what the game uses: the face, colours, hair, clothes and make-up as last saved here)
  const PHOTO_GAME_KEYS = ["name", "sex", "fit", "tone", "eye", "brow", "hair", "beard", "style", "outfit", "makeup", "acc"];
  function photoUnsaved(ph) {
    const was = PH.sims?.find(x => x.id === ph.id);
    return !!was && PHOTO_GAME_KEYS.some(k => JSON.stringify(was[k] ?? null) !== JSON.stringify(ph.spec?.[k] ?? null));
  }
  function photoGameHtml(ph) {
    const g = ph.game;
    if (!g) return "";
    const age = g.age || (PHOTO_AGES.includes(ph.spec?.age) ? ph.spec.age : "Adult"), name = esc(ph.spec?.name || "them");
    const who = `${age === "Child" ? (ph.spec?.sex === "m" ? "boy" : "girl") : (ph.spec?.sex === "m" ? "man" : "woman")}`, ageWord = age.toLowerCase();
    const steps = [
      ph.spec?.style ? "Check their hairstyle and clothes above, and Save any change."
        : ph.L ? "Choose a hairstyle above with Find the closest to the photo, then Save. Without one they get the hairstyle Studio shows them in."
        : "No hairstyle is chosen, so they get the hairstyle Studio shows them in. To choose one, make them again from the photo with Keep the photo ticked.",
      "Close The Sims 2, then press Put in the game below.",
      `In the game, open Create-a-Family and add a Sim. Make them ${/^[AE]/.test(age) ? "an" : "a"} ${ageWord} ${who}: the Sim Bin only lists Sims of the age and sex you've chosen.`,
      "Press the Sim Bin button at the top of the first panel. In its first tab they come first, with a star: pick them and press the tick.",
      "Give them a name, an aspiration and turn-ons, then add them to the family as usual."];
    return `<div class="sc-phgame"><h4>In the game</h4>`
      + hintMore("Put them in the game, then add them to a family from Create-a-Sim's Sim Bin.",
        "The tracker saves them as a saved Sim in the game's SavedSims folder, as Body Shop does, only while the game is closed. "
        + "They wear the game's own hair and clothes (or ones from Downloads). A body shape of fit or fat isn't carried. "
        + "The Sim Bin can show an older picture of them until the game draws them again; the Sim itself is right. "
        + "Once they're in a family the game keeps its own copy, so Undo afterwards only takes them out of the Sim Bin.")
      + `<ol class="sc-phsteps">${steps.map(t => `<li>${t}</li>`).join("")}</ol>`
      + (photoUnsaved(ph) ? `<p class="hint sc-err">You've changed them since the last Save: press Save first, or the game gets them as they were.</p>` : "")
      + (g.err ? `<p class="hint sc-err" role="alert">${esc(g.err)}</p>` : "")
      + (g.recs?.length ? `<p class="hint">In the game as ${g.recs.map(r => `“${esc(r.file.replace(/\.package$/i, ""))}”${r.state === "saved" ? "" : " (not saved properly: Undo takes it out)"}`).join(", ")}.`
        + ` <button type="button" class="btn small" id="scPhGameUndo" title="Takes them out of the Sim Bin; nothing is deleted"${g.busy ? " disabled" : ""}>Undo</button></p>` : "")
      + (g.ask
        ? `<p class="hint">Put ${name} in the game as ${/^[AE]/.test(age) ? "an" : "a"} ${ageWord}? Make sure The Sims 2 is closed.</p>`
          + `<div class="sc-tools"><button type="button" class="btn small primary" id="scPhGameYes"${g.busy ? " disabled" : ""}>Put them in</button>`
          + `<button type="button" class="btn small" id="scPhGameNo"${g.busy ? " disabled" : ""}>Cancel</button></div>`
        : `<div class="sc-tools">${field("Age in the game", `<select id="scPhGameAge">${PHOTO_AGES.map(a => `<option${a === age ? " selected" : ""}>${a}</option>`).join("")}</select>`)}`
          + `<button type="button" class="btn small" id="scPhGameGo" title="Saves them for Create-a-Family; the game must be closed"${g.busy ? " disabled" : ""}>Put in the game</button></div>`)
      + `<div id="scPhGameMsg" aria-live="polite">${g.msg || ""}</div>`
      + (!photoUnsaved(ph) && ph.L && ((ph.spec?.style && ph.codes?.hair) || (ph.spec?.outfit && ph.src) || photoEyeSeen(ph) || ph.browRead?.rgb)
        ? `<p class="hint">Their eyes, brows, hairstyle or clothes can also go in the game in the photo's own colours, to pick in Create-a-Sim.</p><div class="sc-tools">`
          + (photoEyeSeen(ph) ? `<button type="button" class="btn small" id="scPhRecEye" title="A new eye colour from the photo, which they then wear">Eyes in the photo's colour…</button>` : "")
          + (ph.browRead?.rgb ? `<button type="button" class="btn small" id="scPhRecBrow" title="Their brows in the photo's brow colour, which they then wear">Brows in the photo's colour…</button>` : "")
          + (ph.spec.style && ph.codes?.hair ? `<button type="button" class="btn small" id="scPhRecHair" title="Their hairstyle in the photo's hair colour">Hair in the photo's colour…</button>` : "")
          + (ph.spec.outfit && ph.src ? `<button type="button" class="btn small" id="scPhRecCloth" title="Their clothes in the photo's clothes colour">Clothes in the photo's colour…</button>` : "") + `</div>` : "")
      + `</div>`;
  }
  // (Phase 4b, item 9) whether the photo showed the iris well enough to make an eye colour from it: the reading is
  // kept as dark brown when the iris is too dark to tell (lightness under 12), and that is no colour to copy
  const photoEyeSeen = ph => !!(ph.spec && /^#[0-9a-f]{6}$/i.test(ph.codes?.eye || "") && toLab(ph.codes.eye.slice(1).match(/../g).map(h => parseInt(h, 16) / 255))[0] >= 12);
  async function photoGameClick(ph, e, redraw) {
    const g = ph.game;
    if (!g || g.busy) return false;
    if (e.target.closest("#scPhGameGo")) { g.age = document.querySelector("#scPhGameAge")?.value || g.age; g.ask = true; g.msg = ""; redraw(); return true; }
    if (e.target.closest("#scPhGameNo")) { g.ask = false; redraw(); return true; }
    if (e.target.closest("#scPhRecEye")) {   // (Phase 4b, item 9: an eye colour of their own, made from the photo's, which they then wear)
      const sp = ph.spec;
      g.busy = true; redraw();
      let key = null;
      try {
        const got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(S.scene?.hood || current || "")}&kind=eyes&find=`);
        key = (got.items || []).find(x => x.name === "uuface_eye_" + sp.eye)?.key || (got.items || [])[0]?.key || null;
      } catch (er) { g.msg = `<p class="hint sc-err" role="alert">Couldn't start the eye colour: ${esc(why(er))}. Try again.</p>`; }
      g.busy = false;
      if (!key) { if (!g.msg) g.msg = `<p class="hint sc-err" role="alert">Couldn't start the eye colour: the game's eye colours weren't found. Try again.</p>`; redraw(); return true; }
      g.msg = ""; redraw();
      maker({kind: "eyes", key, colour: ph.codes.eye.toLowerCase(), label: `${sp.name}'s eyes`}, got => {
        if (!got?.family || ph.spec !== sp) return;
        sp.eyeg = got.family;
        CUSTOM.clear();   // (the new colour is listed from now on)
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "has" : "have"} the new eye colour. Save to keep it.</p>`;
        redraw();
      });
      return true;
    }
    if (e.target.closest("#scPhRecBrow")) {   // (Phase 4b, item 8: their brows in the photo's brow colour, which they then wear)
      const sp = ph.spec, rgb = ph.browRead.rgb;
      g.busy = true; redraw();
      let key = null;
      try {
        const got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(S.scene?.hood || current || "")}&kind=makeup&find=${encodeURIComponent("uuface_brow" + sp.brow)}`);
        const its = (got.items || []).filter(x => x.what === "eyebrows");
        key = (its.find(x => x.name === `uuface_brow${sp.brow}_${sp.hair}`) || its[0])?.key || null;
      } catch (er) { g.msg = `<p class="hint sc-err" role="alert">Couldn't start the brows: ${esc(why(er))}. Try again.</p>`; }
      g.busy = false;
      if (!key) { if (!g.msg) g.msg = `<p class="hint sc-err" role="alert">Couldn't start the brows: the game's brows weren't found. Try again.</p>`; redraw(); return true; }
      g.msg = ""; redraw();
      maker({kind: "makeup", key, colour: "#" + rgb.map(v => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, "0")).join(""), label: `${sp.name}'s brows`}, got => {
        if (!got?.family || ph.spec !== sp) return;
        sp.cmk = {...(sp.cmk || {}), brows: got.family};
        CUSTOM.clear();
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "has" : "have"} the new brows. Save to keep them.</p>`;
        redraw();
      });
      return true;
    }
    if (e.target.closest("#scPhRecHair")) {   // (0.77: a recolour in the photo's hair colour)
      const sp = ph.spec;
      maker({kind: "hair", key: sp.style, colour: ph.codes.hair.toLowerCase(), label: `${sp.name}'s hairstyle`}, got => {   // (13 Dec 2026: and they wear it)
        if (!got?.family || ph.spec !== sp) return;
        sp.hairg = got.family; if (got.tone && HAIRS.some(h => h[0] === got.tone)) sp.hair = got.tone;
        CUSTOM.clear();   // (the new colour is listed from now on)
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "wears" : "wear"} the new hair colour. Save to keep it.</p>`;
        redraw();
      });
      return true;
    }
    if (e.target.closest("#scPhRecCloth")) {   // (the clothes' colour where the photo shows them: the top, else the legs)
      g.busy = true; g.msg = progHtml(null, "Reading the clothes' colour in the photo"); redraw();
      let me = null;
      try { me = await photoLook(ph); } catch (er) { g.msg = `<p class="hint sc-err" role="alert">Couldn't read the clothes' colour: ${esc(why(er))}. Try again.</p>`; }
      g.busy = false;
      const c = me && (me.top || me.low);
      if (!c) { if (me) g.msg = `<p class="hint sc-err" role="alert">Couldn't read the clothes' colour: they weren't seen clearly in the photo. Choose a colour in the File menu's Recolour instead.</p>`; redraw(); return true; }
      g.msg = ""; redraw();
      maker({kind: "clothes", key: ph.spec.outfit, colour: "#" + c.map(v => v.toString(16).padStart(2, "0")).join(""), label: `${ph.spec.name}'s everyday clothes`});
      return true;
    }
    const yes = e.target.closest("#scPhGameYes"), undo = e.target.closest("#scPhGameUndo");
    if (!yes && !undo) return false;
    g.busy = true; g.msg = progHtml(null, yes ? "Making them for the game" : "Taking them out of the game"); redraw();
    let got;
    try {
      got = yes ? await api("/api/studio/photosim/ingame", {id: ph.id, hood: S.scene.hood || "", age: g.age || "Adult"})
        : await api("/api/studio/photosim/ingame/undo", {hood: S.scene.hood || "", file: g.recs[g.recs.length - 1].file});
    } catch (er) { got = {error: `Couldn't ${yes ? "put them in the game" : "undo it"}: ${why(er)}. Try again.`}; }
    g.busy = false; g.ask = false;
    if (got?.error) g.msg = `<p class="hint sc-err" role="alert">${esc(got.error)}</p>`;
    else if (yes) {
      const notes = [got.held ? `${got.held} face ${got.held === 1 ? "value was" : "values were"} brought within the game's range.` : "",
        got.kept_clothes ? "Their own clothes aren't made for that age, so they wear the game's." : "",
        got.needs ? `They use ${got.needs} ${got.needs === 1 ? "item" : "items"} from Downloads, which the game needs to show them.` : ""].filter(Boolean);
      g.msg = `<p class="hint">Saved. Next, start the game and follow steps 3 to 5 above to find them in the Sim Bin.${notes.length ? " " + esc(notes.join(" ")) : ""}</p>`;
    } else g.msg = `<p class="hint">Taken out of the game. The file is kept in the tracker's data folder.</p>`;
    await photoGameState(ph);
    redraw();
    return true;
  }
  // (0.76) The player's own song into one of the game's stations, with Undo. Sent in pieces (a request holds 4 MB).
  const SONG_MAX = 60_000_000, SONG_PIECE = 2_000_000;
  function songDialog() {
    const st = {file: null, busy: false, msg: "", list: null, stations: [], err: ""};
    const hood = () => S.scene.hood || "";
    const load = async () => {
      let got;
      try { got = await api(`/api/studio/gamesongs?hood=${encodeURIComponent(hood())}`); }
      catch (er) { got = {error: `Couldn't check the game's music: ${why(er)}. Try again.`}; }
      st.list = got.songs || []; st.stations = got.stations || []; st.err = got.error || "";
    };
    dialog("Put a song in the game", `<div id="scSongBody"></div>`, box => {
      const body = box.querySelector("#scSongBody");
      const draw = () => {
        const pick = store.get("scSongStation", "pop"), have = st.stations.some(x => x.key === pick) ? pick : st.stations[0]?.key;
        body.innerHTML = hintMore("Your own song, played on one of the game's radio stations.",
            "The tracker copies it into the game's Music folder, where the game keeps its own stations' songs, only while the game is closed. "
            + "MP3 and WAV songs at 44.1 kHz work, like the game's own music. Undo moves the song out of the game into the tracker's data folder; nothing is deleted.")
          + `<ol class="sc-phsteps"><li>Close The Sims 2.</li><li>Choose the song and a station, then press Put in the game.</li>`
          + `<li>In the game, turn on a stereo or radio and pick that station. Songs for Create-a-Sim, Buy mode or Build mode play there instead.</li>`
          + `<li>Your song is listed with the station's own in the game's Options, then Audio, where it can be switched off.</li></ol>`
          + (st.err ? `<p class="hint sc-err" role="alert">${esc(st.err)}</p>` : "")
          + `<div class="sc-songpick"><div class="sc-tools"><button type="button" class="btn small" id="scSongFile"${st.busy ? " disabled" : ""}>Choose a song…</button>`
          + `<span class="hint">${st.file ? esc(st.file.name) : "No song chosen"}</span></div>`
          + `<input type="file" id="scSongIn" accept=".mp3,.wav,audio/mpeg,audio/wav" hidden>`
          + `<div class="sc-tools">${field("Station", `<select id="scSongStation"${st.stations.length ? "" : " disabled"}>${st.stations.map(x => `<option value="${esc(x.key)}"${x.key === have ? " selected" : ""}>${esc(x.name)}</option>`).join("")}</select>`)}`
          + `<button type="button" class="btn small primary" id="scSongGo" title="Copies it into that station; the game must be closed"${st.file && st.stations.length && !st.busy ? "" : " disabled"}>Put in the game</button></div></div>`
          + `<div id="scSongMsg" aria-live="polite">${st.msg}</div>`
          + (st.list?.length ? `<h4>In the game</h4><ul class="sc-songs">${st.list.map((r, i) => `<li>“${esc(r.file.replace(/\.(mp3|wav)$/i, "").replace(/^Sims 2 Tracker /, ""))}” on ${esc(r.station_name)}`
              + `${r.state === "saved" ? "" : " (not saved properly: Undo takes it out)"} <button type="button" class="btn small" data-song-undo="${i}" title="Takes it out of the game; nothing is deleted"${st.busy ? " disabled" : ""}>Undo</button></li>`).join("")}</ul>` : "");
      };
      body.addEventListener("click", async e => {
        if (st.busy) return;
        if (e.target.closest("#scSongFile")) return body.querySelector("#scSongIn").click();
        const undo = e.target.closest("[data-song-undo]"), go = e.target.closest("#scSongGo");
        if (!undo && !go) return;
        st.busy = true;
        let got;
        try {
          if (undo) {
            st.msg = progHtml(null, "Taking it out of the game"); draw();
            const row = st.list[+undo.dataset.songUndo];
            got = await api("/api/studio/gamesong/undo", {hood: hood(), file: row.file, station: row.station});
            if (!got.error) st.msg = `<p class="hint">Taken out of the game. The song is kept in the tracker's data folder.</p>`;
          } else {
            const f = st.file, station = body.querySelector("#scSongStation").value;
            store.set("scSongStation", station);
            const buf = new Uint8Array(await f.arrayBuffer());
            for (let at = 0; at < buf.length; at += SONG_PIECE) {
              st.msg = progHtml(100 * at / buf.length, "Sending the song"); draw();
              await api("/api/studio/gamesong/piece", {at, total: buf.length, b64: toB64(buf.subarray(at, at + SONG_PIECE))});
            }
            st.msg = progHtml(null, "Checking it and putting it in the game"); draw();
            got = await api("/api/studio/gamesong", {hood: hood(), station, total: buf.length, name: f.name.replace(/\.[^.]+$/, "")});
            if (!got.error) {
              st.msg = `<p class="hint">Saved. It's on ${esc(got.station_name)} next time the game starts.</p>`;
              st.file = null;
            }
          }
        } catch (er) { got = {error: `Couldn't ${undo ? "undo it" : "put it in the game"}: ${why(er)}. Try again.`}; }
        st.busy = false;
        if (got?.error) st.msg = `<p class="hint sc-err" role="alert">${esc(got.error)}</p>`;
        await load(); draw();
      });
      body.addEventListener("change", e => {
        if (e.target.id === "scSongStation") store.set("scSongStation", e.target.value);
        if (e.target.id !== "scSongIn") return;
        const f = e.target.files[0]; e.target.value = "";
        if (!f) return;
        if (f.size > SONG_MAX) { st.msg = `<p class="hint sc-err" role="alert">Couldn't use that song: it's bigger than 60 MB. Try a shorter one.</p>`; return draw(); }
        if (!/\.(mp3|wav)$/i.test(f.name)) { st.msg = `<p class="hint sc-err" role="alert">Couldn't use that song: the game plays MP3 and WAV songs. Try one of those.</p>`; return draw(); }
        st.file = f; st.msg = ""; draw();
      });
      body.innerHTML = progHtml(null, "Looking at the game's music");
      load().then(() => { if (body.isConnected) draw(); });
    });
  }
  // (0.80, mod tools 12f) Everything the tracker put into this neighbourhood's game, in one list: photo Sims in the
  // Sim Bin, songs on the radio and recolours, each with its own Undo (the same routes as their own dialogs).
  const MADE_KINDS = [
    {key: "sims", list: "/api/studio/photosim/ingame", undo: "/api/studio/photosim/ingame/undo", title: "Sims in the Sim Bin",
     name: r => (r.what || r.file).replace(/^Sims 2 Tracker /, "")},
    {key: "songs", list: "/api/studio/gamesongs", undo: "/api/studio/gamesong/undo", title: "Songs on the radio",
     name: r => `“${r.file.replace(/\.(mp3|wav)$/i, "").replace(/^Sims 2 Tracker /, "")}” on ${r.station_name}`},
    {key: "recolours", list: "/api/studio/recolours", undo: "/api/studio/recolour/undo", title: "Colours of hair, clothes and furniture",
     name: r => r.what || r.file}];
  function madeDialog() {
    const hood = () => S.scene.hood || "";
    const st = {lists: {}, errs: [], msg: "", busy: false};
    const load = async () => {
      st.errs = [];
      await Promise.all(MADE_KINDS.map(async k => {
        try {
          const got = await api(`${k.list}?hood=${encodeURIComponent(hood())}`);
          st.lists[k.key] = got[k.key] || [];
          if (got.error) st.errs.push(got.error);
        } catch (er) { st.lists[k.key] = []; st.errs.push(`Couldn't list ${k.title.toLowerCase()}: ${why(er)}. Try again.`); }
      }));
    };
    dialog("What the tracker put in the game", `<div id="scMadeBody"></div>`, box => {
      const body = box.querySelector("#scMadeBody");
      const when = t => t ? new Date(t * 1000).toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"}) : "";
      const draw = () => {
        const all = MADE_KINDS.filter(k => st.lists[k.key]?.length);
        body.innerHTML = hintMore("Everything Studio put into this neighbourhood's game, with Undo for each.",
            "Undo needs the game closed. It moves the file out of the game into the tracker's data folder, so nothing is deleted. "
            + "Items added from Mod The Sims are on the Custom content page, whose Undo takes them out.")
          + [...new Set(st.errs)].map(e => `<p class="hint sc-err" role="alert">${esc(e)}</p>`).join("")
          + (all.length ? all.map(k => `<h4>${k.title}</h4><ul class="sc-songs">${st.lists[k.key].map((r, i) => `<li>${esc(k.name(r))}`
              + `${r.made ? ` <span class="hint">${esc(when(r.made))}</span>` : ""}${r.state === "saved" ? "" : " <span class=\"hint\">(not saved properly: Undo takes it out)</span>"}`
              + ` <button type="button" class="btn small" data-made-undo="${k.key}:${i}" title="Takes it out of the game; nothing is deleted"${st.busy ? " disabled" : ""}>Undo</button></li>`).join("")}</ul>`).join("")
            : `<p class="hint">Nothing yet. Photo Sims, songs and recolours you put in the game are listed here.</p>`)
          + `<div aria-live="polite">${st.msg}</div>`;
      };
      body.addEventListener("click", async e => {
        const b = e.target.closest("[data-made-undo]");
        if (!b || st.busy) return;
        const [key, i] = b.dataset.madeUndo.split(":"), k = MADE_KINDS.find(x => x.key === key), r = st.lists[key][+i];
        st.busy = true; st.msg = progHtml(null, "Taking it out of the game"); draw();
        try {
          let got = await api(k.undo, {hood: hood(), file: r.file});
          if (got.ask) {   // (an eye colour that Sims carry: rule C, the player sees who first)
            if (!confirm("Take this eye colour out of the game? These Sims carry it, and their children can inherit it:\n\n"
            + got.sims.map(x => `${x.name} (${x.hood})`).join("\n") + (got.count > got.sims.length ? `\nand ${got.count - got.sims.length} more` : "")
            + "\n\nThe game won't have the colour for them any more.")) { st.busy = false; st.msg = ""; return draw(); }
            got = await api(k.undo, {hood: hood(), file: r.file, confirm: true});
          }
          st.msg = got.error ? `<p class="hint sc-err" role="alert">${esc(got.error)}</p>` : `<p class="hint">Taken out of the game: ${esc(k.name(r))}. It's kept in the tracker's data folder.</p>`;
        } catch (er) { st.msg = `<p class="hint sc-err" role="alert">${esc(/^(Couldn't|Close) /.test(er?.message || "") ? er.message : `Couldn't undo it: ${why(er)}. Try again.`)}</p>`; }
        st.busy = false;
        await load(); draw();
      });
      body.innerHTML = progHtml(null, "Looking at what's in the game");
      load().then(() => { if (body.isConnected) draw(); });
    });
  }
  // (0.79) An item from a Mod The Sims page the player pastes: the tracker's own update route reads the page, downloads
  // the picked files, unpacks them, checks Downloads with them in (and looks inside every file), then installs them
  // into Downloads\Sims 2 Tracker downloads\<page title> with the game closed. Undo is the Custom content page's.
  function mtsDialog() {
    const inst = parseInt(S.scene.hood, 10);
    const st = {url: store.get("scMtsUrl", ""), page: null, pick: new Set(), job: null, msg: "", busy: false};
    const bad = t => `<p class="hint sc-err" role="alert">${esc(t)}</p>`;
    dialog("Add from Mod The Sims", `<div id="scMtsBody"></div>`, box => {
      const body = box.querySelector("#scMtsBody");
      let timer = 0;
      const poll = async () => {
        clearTimeout(timer);
        if (!body.isConnected) return;
        let got;
        try { got = (await api(`/api/ccsources?instance=${inst}`)).update; } catch (er) { st.msg = bad(`Couldn't follow the download: ${why(er)}. Try again.`); return draw(); }
        st.job = got;
        if (got.state === "running") timer = setTimeout(poll, 800);
        draw();
      };
      const files = j => j.items.flatMap(it => it.add.map(([rel]) => rel));
      const draw = () => {
        const j = st.job, run = j?.state === "running", ready = j?.state === "ready" && j.folder;
        let h = hintMore("Custom content from a Mod The Sims page, put in your Downloads folder in a folder of its own.",
            "The tracker downloads only from Mod The Sims, and only what you tick. Before anything goes in, it unpacks the download, checks your Downloads folder "
            + "with it in, and looks inside every file for damage the game doesn't check. A damaged file isn't installed. Installing needs the game closed. "
            + "The item is linked to its page, so the Custom content page can find updates for it, and its Undo takes it out again (nothing is deleted).")
          + `<ol class="sc-phsteps"><li>Find the item on Mod The Sims and copy the address of its page.</li><li>Paste it here and press Read the page.</li>`
          + `<li>Tick the downloads you want, then Get it ready.</li><li>Close The Sims 2 and press Install.</li></ol>`
          + `<div class="sc-tools">${field("Page address", `<input type="url" id="scMtsUrl" value="${esc(st.url)}" placeholder="https://modthesims.info/d/…" size="38"${run || st.busy ? " disabled" : ""}>`)}`
          + `<button type="button" class="btn small" id="scMtsRead"${run || st.busy ? " disabled" : ""}>Read the page</button></div>`;
        if (st.page && !ready && !run) {
          h += `<h4>${esc(st.page.title)}</h4>`
            + (st.page.have.length ? `<p class="hint">Already in your Downloads from this page: ${esc(st.page.have.join(", "))}. The Custom content page's Updates keeps it up to date.</p>` : "")
            + `<div class="sc-mtsfiles" role="group" aria-label="Downloads on the page">${st.page.files.map(f => `<label><input type="checkbox" data-mts-file="${f.file}"${st.pick.has(f.file) ? " checked" : ""}> ${esc(f.name)}</label>`).join("")}</div>`
            + `<div class="sc-tools"><button type="button" class="btn small primary" id="scMtsGo" title="Downloads, unpacks and checks it; nothing changes yet"${st.pick.size && !st.busy ? "" : " disabled"}>Get it ready</button></div>`;
        }
        if (run) h += progHtml(j.progress != null ? j.progress * 100 : null, j.text || "Working");   // (the job counts 0-1, as the Custom content page reads it)
        if (j?.state === "error") h += bad(j.error || "Couldn't get it ready. Try again.");
        if (ready) {
          const list = files(j);
          h += `<h4>Ready to install</h4><p class="hint">Into <code>Downloads\\${esc(j.folder)}</code>:</p><ul>${list.map(r => `<li>${esc(r.split(/[\\/]/).pop())}</li>`).join("")}</ul>`
            + (j.skipped?.length ? `<p class="hint">Left out: ${esc(j.skipped.join("; "))}</p>` : "")
            + (j.damaged?.length ? bad(`It can't be installed: ${j.damaged.map(d => `${d.file.split(/[\\/]/).pop()}: ${d.detail}`).join(" ")} Try another download from the page.`) : "")
            + (j.problems?.length ? `<div class="banner" role="status">⚠ <div><b>The check found ${j.problems.length === 1 ? "a problem" : j.problems.length + " problems"} with it in.</b><ul>${j.problems.map(f => `<li>${esc(f.detail)}</li>`).join("")}</ul>You can still install it, and Undo takes it out again.</div></div>` : "")
            + (j.notes?.length ? `<p class="hint">Worth a look: ${esc(j.notes.map(f => f.detail).join(" "))}</p>` : "")
            + (!j.damaged?.length && !j.problems?.length ? `<p class="hint">Checked: nothing wrong found.</p>` : "")
            + `<div class="sc-tools">${j.damaged?.length ? "" : `<button type="button" class="btn small primary" id="scMtsInstall" title="Puts it in Downloads; the game must be closed"${st.busy ? " disabled" : ""}>Install</button>`}`
            + `<button type="button" class="btn small" id="scMtsCancel"${st.busy ? " disabled" : ""}>Cancel</button></div>`;
        } else if (j?.state === "ready") h += `<p class="hint">An update from the Custom content page is waiting to be installed or cancelled there first.</p>`;
        body.innerHTML = h + `<div aria-live="polite">${st.msg}</div>`;
      };
      body.addEventListener("change", e => {
        const f = e.target.closest("[data-mts-file]");
        if (f) { st.pick[f.checked ? "add" : "delete"](+f.dataset.mtsFile); draw(); }
      });
      body.addEventListener("click", async e => {
        if (st.busy) return;
        if (!inst) return;
        const read = e.target.closest("#scMtsRead"), go = e.target.closest("#scMtsGo"), inst_ = e.target.closest("#scMtsInstall"), cancel = e.target.closest("#scMtsCancel");
        if (!read && !go && !inst_ && !cancel) return;
        if (inst_) {   // (phase 3.2) the last session came close to the game's memory limit: said before adding more
          const w = (await api(`/api/memorypeak?instance=${inst}`).catch(() => null))?.peak?.warn;
          if (w && !confirm(`⚠ ${w}\n\nInstall it anyway?`)) return;
        }
        st.busy = true; st.msg = "";
        try {
          if (read) {
            st.url = body.querySelector("#scMtsUrl").value.trim(); store.set("scMtsUrl", st.url);
            st.msg = progHtml(null, "Reading the page on Mod The Sims"); draw();
            const got = await api("/api/ccupdate", {instance: inst, action: "look", url: st.url});
            st.msg = got.error ? bad(got.error) : "";
            st.page = got.error ? null : got; st.pick = new Set(got.files?.length === 1 ? [got.files[0].file] : []);
          } else if (go) {
            await api("/api/ccupdate", {instance: inst, action: "add", url: st.url, files: [...st.pick]});
            st.busy = false; return poll();
          } else if (inst_) {
            st.msg = progHtml(null, "Installing"); draw();
            const got = await api("/api/ccupdate", {instance: inst, action: "install"});
            st.msg = got.errors?.length ? bad(`Couldn't install all of it: ${got.errors.join("; ")}. Try again.`)
              : `<p class="hint">Installed: ${got.installed.length} file${got.installed.length === 1 ? "" : "s"}. It's in the game next time it starts. The Custom content page's Undo takes it out again.</p>`;
            st.page = null; st.pick.clear();
            st.job = null;
          } else {
            await api("/api/ccupdate", {instance: inst, action: "cancel"});
            st.job = null;
          }
        } catch (er) {
          st.msg = bad(/^(Couldn't|Close) /.test(er?.message || "") ? er.message
            : `Couldn't ${read ? "read the page" : inst_ ? "install it" : go ? "get it ready" : "cancel it"}: ${why(er)}. Try again.`);
        }
        st.busy = false; draw();
      });
      body.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "scMtsUrl") { e.preventDefault(); body.querySelector("#scMtsRead")?.click(); } });
      if (!inst) st.msg = bad("Open a neighbourhood first: items are added to the game that plays it.");
      draw();
      if (inst) poll();
    });
  }
  // (0.77) A photo Sim's hairstyle or clothes in a new colour, as a recolour in the game (Create-a-Sim lists it), with
  // Undo. preset: {key, colour "#rrggbb", name, from} (from the photo dialog: the photo's own colour)
  const RECOLOUR_KIND = {hair: "hair", top: "top", bottom: "bottom", body: "outfit"};
  // (Make for the game, stage 1: studio/web/maker.js) the one screen for colours made for the game, over Scene; a
  // photo Sim's hairstyle or clothes start it in the photo's own colour (the 0.77 recolour dialog moved in there)
  function maker(start = null, onMade = null) {
    window.Studio?.maker?.({hood: S.scene?.hood || current, ...(start ? {start} : {}), ...(onMade ? {onMade} : {})});
  }
  function photoDialog(edit = null) {
    const ph = {run: 0, sexTouched: !!edit, accOn: PH.accOn ?? (edit ? !!Object.keys(edit.acc || {}).length : undefined), sims: PH.simsStyle ?? !!edit?.sims, age: edit?.age || "Adult", spec: edit ? {...edit, fit: {...edit.fit}} : null, L: null, cv: null, strength: edit?.strength || 1.5, raw: null, id: edit?.id || null, n: 0, more: [], moreN: 0};   // (1.5, the default: the photo as it is (0.62: fitNow draws and adjusts until the Sim matches); first, because the face model sees only about half a face's shape)
    PH.open = ph;   // (the bench reads the whole fit from here: the dialog shows one slider group, in steps of 5)
    // (Part 7) the steps across the top, each a button to its part; the current one marked
    const STEPS = [["photo", "Photo"], ["face", "Face"], ["wear", "Hair and clothes"], ["save", "Save"], ["game", "In the game"]];
    dialog(edit ? `Change ${esc(edit.name)}` : "A Sim from a photo",
      `<ol class="sc-steps" id="scPhSteps" aria-label="Steps">${STEPS.map(([k, t], n) => `<li><button type="button" class="sc-step" data-ph-step="${k}"><b>${n + 1}</b> ${t}</button></li>`).join("")}</ol>`
      + `<div class="sc-ph2"><div class="sc-ph2-photos">`
      + (edit ? "" : `<div class="sc-tools"><button type="button" class="btn small primary" id="scPhFile">Choose a photo…</button>`
        + field("Sex", `<select id="scPhSex"><option value="f">Female</option><option value="m">Male</option></select>`)
        + field("Age", `<select id="scPhAge" title="The age the photo shows">${PHOTO_AGES.map(a => `<option${a === "Adult" ? " selected" : ""}>${a}</option>`).join("")}</select>`) + `</div>`
        + `<input type="file" id="scPhIn" accept="image/png, image/jpeg, image/webp, .jpg, .jpeg, .png, .webp, .heic, .heif" hidden>`)
      + `<div class="sc-phbox" id="scPhPhotoBox"${edit ? " hidden" : ""}><canvas id="scPhPhoto" aria-label="The photo"></canvas><p class="sc-phempty">Your photo shows here<small>A clear photo, face on, works best. Or drop one here. A second one from the side helps a lot.</small></p></div>`
      + `<div id="scPhMore"></div>`
      + `<label class="sc-check" id="scPhKeepRow"${edit?.photo ? "" : " hidden"}><input type="checkbox" id="scPhKeep"${edit?.photo ? " checked" : ""}> Keep the photos with them, to change them from these later</label>`
      + (edit ? "" : `<p class="hint">Unless you keep the photos, only the face's slider amounts and colours are kept.</p>`)
      + `</div><div class="sc-ph2-view">`
      + `<div class="sc-phbox sc-ph3dbox" id="scPhSimBox"><canvas id="scPh3d" tabindex="0" aria-label="Their Sim: drag, or use the arrow keys, to turn them"></canvas><canvas id="scPhSim" hidden></canvas>`
      + `<p class="sc-phempty">Their Sim shows here<small>It's made from the photo in about half a minute.</small></p></div>`
      + `<div class="sc-ph3dbar"><div class="sc-seg" role="group" aria-label="View">${[["face", "Face"], ["body", "Whole body"]].map(([k, t]) => `<button type="button" class="chip-btn${k === (PH.view3 || "face") ? " on" : ""}" data-ph-view="${k}" aria-pressed="${k === (PH.view3 || "face")}">${t}</button>`).join("")}</div>`
      + `<span class="sc-ph3dturn"><button type="button" class="btn small" data-ph-turn="-1" title="Turn them to their right">Turn left</button><button type="button" class="btn small" data-ph-turn="0" title="Face on again">Face on</button><button type="button" class="btn small" data-ph-turn="1" title="Turn them to their left">Turn right</button></span></div>`
      + `<p class="hint">Drag the Sim to turn them all the way round.</p>`
      + `</div><div class="sc-ph2-set"><p class="hint" id="scPhProg" aria-live="polite"></p><div id="scPhSet"></div></div></div>`, box => {
      box.classList.add("sc-phdlg");
      const prog = box.querySelector("#scPhProg"), set = box.querySelector("#scPhSet"), simCv = box.querySelector("#scPhSim");
      // (Part 7) an empty box says what will show in it, until something is drawn there (its width set)
      for (const cv of box.querySelectorAll(".sc-phbox canvas")) new MutationObserver(() => cv.parentElement.classList.add("has")).observe(cv, {attributes: true, attributeFilter: ["width", "height"]});
      if (edit) box.querySelector("#scPhSimBox").classList.add("has");
      const stepNow = () => !ph.spec ? "photo" : !ph.id ? (ph.spec.style || ph.spec.outfit ? "wear" : "face") : photoUnsaved(ph) ? "save" : "game";
      const steps = () => {
        const on = stepNow(), at = STEPS.findIndex(x => x[0] === on);
        box.querySelectorAll("[data-ph-step]").forEach((b, n) => { b.classList.toggle("on", n === at); b.classList.toggle("done", n < at); if (n === at) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current"); });
      };
      steps();
      box.querySelector("#scPhSteps").addEventListener("click", e => {
        const k = e.target.closest("[data-ph-step]")?.dataset.phStep;
        if ((k === "face" || k === "wear") && ph.spec && ph.tab !== k) { ph.tab = k; settings(); }   // (13 Dec 2026: its tab opened)
        const to = {photo: "#scPhPhotoBox:not([hidden]), #scPhSimBox", face: "[data-ph-grp], #scPhName", wear: "#scPhStyle", save: "#scPhSave", game: ".sc-phgame, #scPhSave"}[k];
        const el = to && box.querySelector(to);
        if (el) { el.scrollIntoView({block: "nearest", behavior: "smooth"}); (el.matches("button, select, input") ? el : el.querySelector("button, select, input"))?.focus({preventScroll: true}); }
      });
      const show = async () => {   // (the fitted face, drawn front on beside the photo)
        const n = ++ph.n;
        try {
          const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${ph.age}&spec=${encodeURIComponent(JSON.stringify(ph.spec))}`);
          if (got?.error) throw new Error(got.error);
          const map = await headMap(ph.spec.sex, ph.age).catch(() => null) || {opts: {}};
          const h = await drawHead(got.face, 360, {...map.opts, hair: true, asSeen: true});   // (0.72c: not the mirror image)
          if (n !== ph.n || !box.isConnected) return;
          simCv.width = simCv.height = 360; simCv.getContext("2d").drawImage(h.cv, 0, 0);
          view3(n);
        } catch (e) { if (n === ph.n) prog.textContent = `Couldn't draw the face: ${lc(String(e.message || "the tracker didn't answer")).replace(/\.$/, "")}. Try again.`; }
      };
      // (13 Dec 2026) their Sim in 3D beside the photos: the whole Sim in their clothes, framed on the face or the whole
      // body, turned all the way round by dragging, the arrow keys or the buttons. Made again for each change (its
      // framing is set when it's made); one drawing context, given back when the window closes.
      let cv3 = box.querySelector("#scPh3d");
      const host3 = box.querySelector("#scPhSimBox");
      ph.yaw = 0;
      const paint3 = () => {
        const v = PH.dlgView;
        if (!v) return;
        const [lo, hi] = v.range || [0, 1.8], face = (PH.view3 || "face") === "face";
        v.draw(ph.yaw, face ? 0.05 : 0.08, face ? 5 : 1, face ? hi - 0.11 - (lo + hi) / 2 : 0);   // (face: the head and neck fill the view)
      };
      const cv3Handlers = [];
      const view3 = async n => {
        let got;
        try {
          await ready3d();
          got = await api(`/api/studio/photo/face.json?hood=${encodeURIComponent(S.scene.hood)}&age=${ph.age}&spec=${encodeURIComponent(JSON.stringify(ph.spec))}`);
        } catch (e) { console.warn("photo Sim: the 3D view couldn't be drawn", e); return; }
        if (n !== ph.n || !box.isConnected || got?.error || !got?.face) return;
        PH.dlgView?.close?.(); PH.dlgView = null;
        {   // (a closed view loses its canvas's picture for good, so each Sim drawn gets a new canvas, keeping its handlers)
          const fresh = cv3.cloneNode(false);
          for (const [k, f] of cv3Handlers) fresh.addEventListener(k, f);
          cv3.replaceWith(fresh); cv3 = fresh;
        }
        const r = host3.getBoundingClientRect(), w = Math.max(240, Math.round(r.width)), h = Math.max(300, Math.round(r.height)), dpr = devicePixelRatio || 1;
        const v = S3View(cv3, [got.face], {size: [w * dpr | 0, h * dpr | 0], places: [{x: 0, y: 0, turn: 0}], shadows: () => true, onReady: () => paint3()});
        if (!v) return;
        PH.dlgView = v;
        cv3.style.width = w + "px"; cv3.style.height = h + "px";
        try { const sk = M.skeleton(got.face.studio); v.poseActor(0, M.bonesOf(sk, M.world(sk))); } catch {}
        host3.classList.add("has");
        paint3();
      };
      {
        let drag = null;
        const up = () => { drag = null; };
        cv3Handlers.push(["pointerdown", e => { drag = {x: e.clientX, yaw: ph.yaw}; cv3.setPointerCapture(e.pointerId); }],
          ["pointermove", e => { if (!drag) return; ph.yaw = drag.yaw + (e.clientX - drag.x) * 0.012; paint3(); }],
          ["pointerup", up], ["pointercancel", up],
          ["keydown", e => {
            const d = {ArrowLeft: -1, ArrowRight: 1}[e.key];
            if (d) { e.preventDefault(); ph.yaw += d * Math.PI / 12; paint3(); } else if (e.key === "Home") { e.preventDefault(); ph.yaw = 0; paint3(); }
          }]);
        for (const [k, f] of cv3Handlers) cv3.addEventListener(k, f);
        box.querySelector(".sc-ph3dbar").addEventListener("click", e => {
          const b = e.target.closest("button");
          if (!b) return;
          if (b.dataset.phView) {
            PH.view3 = b.dataset.phView;
            box.querySelectorAll("[data-ph-view]").forEach(x => { const on = x === b; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on); });
          } else if (b.dataset.phTurn) { const d = +b.dataset.phTurn; ph.yaw = d ? ph.yaw + d * Math.PI / 4 : 0; }
          paint3();
        });
      }
      let showT = 0;
      const later = () => { clearTimeout(showT); showT = setTimeout(show, 250); };
      // (0.48) their hairstyle: the game's choice, or one of the closest to the photo (once looked for)
      const outfitHtml = sp => {   // (0.50) their everyday clothes: the game's choice, or one of the closest to the photo
        const list = [...(ph.outfits || [])];
        if (sp.outfit && !list.some(x => x[0] === sp.outfit)) list.unshift([sp.outfit, sp.oname || "Chosen before", "", -1]);
        return `<div class="sc-mvrow">` + field("Clothes", `<select id="scPhOutfit"><option value="">The game's choice</option>`
            + list.map(([k, nm, file, sc]) => `<option value="${esc(k)}"${k === sp.outfit ? " selected" : ""}>${esc(wearName(nm))}${file ? " (Downloads)" : ""}${sc >= 0 ? `: ${Math.round(sc * 100)}% alike` : ""}</option>`).join("") + `</select>`)
          + (ph.L ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhOutfitFind"${ph.finding ? " disabled" : ""}>${ph.outfits ? "Look again" : "Find the closest to the photo"}</button></div>` : "")
          // (0.72, B6) the game's three body shapes: fit and fat change the bare skin, and fat the clothes too
          + (photoFitAge(ph) !== "Child" ? field("Body", `<select id="scPhBody" title="Their build, as the game's fitness and weight show it">${[["", "Normal"], ["fit", "Fit"], ["fat", "Fat"]].map(([k, t]) => `<option value="${k}"${k === (sp.body || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`) : "")
          + `</div>`;
      };
      const hairStyleHtml = sp => {
        const list = [...(ph.styles || [])];
        if (sp.style && !list.some(x => x[0] === sp.style)) list.unshift([sp.style, sp.sname || "Chosen before", "", -1]);
        return `<div class="sc-mvrow">` + field("Hairstyle", `<select id="scPhStyle"><option value="">The game's choice</option>`
            + list.map(([k, nm, file, sc]) => `<option value="${esc(k)}"${k === sp.style ? " selected" : ""}>${esc(wearName(nm))}${file ? " (Downloads)" : ""}${sc >= 0 ? `: ${Math.round(sc * 100)}% alike` : ""}</option>`).join("") + `</select>`)
          + (ph.L ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhStyleFind"${ph.finding ? " disabled" : ""}>${ph.styles ? "Look again" : "Find the closest to the photo"}</button></div>` : "")
          + `</div>`;
      };
      // (0.70c) Glasses and jewellery: a tick box, off unless this Sim has some, then a menu each
      const accHtml = sp => {
        ph.accOn ??= !!Object.keys(sp.acc || {}).length;
        const at = `${{Child: 1, Teen: 2, Elder: 4}[ph.age] || 3}${sp.sex}`;
        return `<label class="sc-check"><input type="checkbox" id="scPhAcc"${ph.accOn ? " checked" : ""}> Glasses and jewellery</label>`
          + (!ph.accOn && ph.glasses ? `<p class="hint">The photo shows ${ph.glasses === "sun" ? "sunglasses" : "glasses"}: tick Glasses and jewellery to add them.</p>` : "")
          + (ph.accOn ? `<div class="sc-mvrow">` + ACC_MENUS.map(([k, t]) => field(t, `<select id="scPhAcc-${k}"><option value="">None</option>`
             + Object.entries(ACC[k] || {}).filter(([key, x]) => x.at[at] || sp.acc?.[k] === key).map(([key, x]) => `<option value="${esc(key)}"${sp.acc?.[k] === key ? " selected" : ""}>${esc(x.name)}</option>`).join("") + `</select>`)).join("") + `</div>` : "");
      };
      const settings = () => {
        const sp = ph.spec, opt = (list, v) => list.map(([k, t]) => `<option value="${k}"${k === v ? " selected" : ""}>${t}</option>`).join("");
        if (ph.id && sp?.v === 2 && !ph.game) { ph.game = {}; photoGameState(ph).then(() => { if (box.isConnected) settings(); }); }
        const grp = store.get("scPhGroup", "nose"), names = Object.keys(S.photoSliders || {});
        set.inert = false;
        // (Phase 2, 2.1) custom items listed after the game's in each menu, as "c:<GUID>" (the game's value is kept beside it)
        const cu = customNow(sp.sex, ph.age || "Adult") || (customLoad(sp.sex, ph.age || "Adult").then(t => { if (t && box.isConnected && ph.spec === sp) settings(); }), null);
        const copt = (list, v) => (list || []).map(it => `<option value="c:${it.id}"${it.id === v ? " selected" : ""}>${esc(it.name)} (custom)</option>`).join("");
        const cmk = sp.cmk || {}, beardC = cmk.beard || cmk.stubble || "";
        const P = {face: "", col: "", wear: "", more: "", end: ""};   // (13 Dec 2026: the settings in tabs)
        P.face = field("Name", `<input type="text" id="scPhName" maxlength="60" value="${esc(sp.name)}">`);
        P.col += `<div class="sc-mvrow">${field("Skin", `<select id="scPhTone">${opt(TONES, sp.skin ? "" : sp.tone)}${copt(cu?.skin, sp.skin)}${sp.skin && !cu?.skin?.some(x => x.id === sp.skin) ? `<option value="c:${sp.skin}" selected>Custom skin</option>` : ""}</select>`)}`
          + `${field("Eyes", `<select id="scPhEye">${opt(EYES, sp.eyeg ? "" : sp.eye)}${copt(cu?.eye, sp.eyeg)}${sp.eyeg && !cu?.eye?.some(x => x.id === sp.eyeg) ? `<option value="c:${sp.eyeg}" selected>Custom eyes</option>` : ""}</select>`)}`
          + `${field("Hair colour", `<select id="scPhHair">${opt(HAIRS, sp.hairg ? "" : sp.hair)}${copt(cu?.hair, sp.hairg)}${sp.hairg && !cu?.hair?.some(x => x.id === sp.hairg) ? `<option value="c:${sp.hairg}" selected>Custom colour</option>` : ""}</select>`)}`
          + `${field("Brows", `<select id="scPhBrow">${opt(BROWS, cmk.brows ? "" : sp.brow)}${copt(cu?.makeup?.brows, cmk.brows)}</select>`)}`
          + (sp.sex === "m" ? field("Facial hair", `<select id="scPhBeard">${opt(BEARDS, beardC ? null : sp.beard || "")}${copt([...(cu?.makeup?.beard || []), ...(cu?.makeup?.stubble || [])], beardC)}</select>`) : "") + `</div>`
          + (ph.codes && ph.L ? `<p class="hint" title="Colours read from the photo, before the game's nearest were picked">From the photo: `
             + [["skin", "Skin"], ["eye", "eyes"], ["hair", "hair"]].filter(([k]) => ph.codes[k]).map(([k, t]) => `${t} <span style="display:inline-block;width:0.9em;height:0.9em;border-radius:2px;border:1px solid rgba(0,0,0,0.25);vertical-align:-0.1em;background:${ph.codes[k]}"></span> ${ph.codes[k].toUpperCase()}`).join(", ")
             + (ph.codes.ref ? " (hair and eyes evened by the white or grey you clicked)" : ph.codes.evened ? " (light evened by the whites of the eyes)" : "")
             + (ph.leadName ? `. Read from ${esc(ph.leadName)}, the best-lit photo` : "") + `.</p>` + colourCheckHtml(ph, sp, cu) : "")
          + (MAKEUP ? `<div class="sc-mvrow">` + MAKEUP_KINDS.map(([k, t]) => field(t, `<select id="scPhMk-${k}"><option value="">None</option>`
             + (MAKEUP[k]?.items || []).map(i => `<option value="${esc(i.tex)}"${!cmk[k] && sp.makeup?.[k] === i.tex ? " selected" : ""}>${esc(i.name)}</option>`).join("") + copt(cu?.makeup?.[k], cmk[k]) + `</select>`)).join("") + `</div>` : "");
        P.more += (ACC ? accHtml(sp) : "")
          + marksHtml(ph, sp);
        P.face += (photoFitAge(ph) === "Adult" && (ph.distinctFit || ph.id) ? `<label class="sc-check" title="Their stand-out features made stronger. Less like the photo."><input type="checkbox" id="scPhSims"${ph.sims ? " checked" : ""}> Bolder features, like a game Sim</label>` : "");
        P.wear += hairStyleHtml(sp) + outfitHtml(sp);
        P.face += (ph.L ? field("How closely to follow the photo", `<input type="range" id="scPhStrength" min="50" max="200" step="10" value="${Math.round(ph.strength * 100)}">`)
            + `<div class="sc-tools"><button type="button" class="btn small" id="scPhCloser" title="Tries more slider changes; about half a minute"${ph.finding ? " disabled" : ""}>Find a closer likeness</button></div>` : "")
          + `<div class="sc-seg" role="group" aria-label="Face sliders">${SLIDER_GROUPS.map(([k, t]) => `<button type="button" class="chip-btn${k === grp ? " on" : ""}" data-ph-grp="${k}" aria-pressed="${k === grp}">${t}</button>`).join("")}</div>`
          + `<div class="sc-phsliders">${names.filter(n => (SLIDER_GROUPS.find(g => g[0] === grp)?.[2] || /x^/).test(n.replace(/^uumod/, ""))).map(n =>
              field(esc(sliderLabel(n)), `<input type="range" min="-100" max="100" step="5" data-ph-slider="${n}" value="${Math.round(100 * (sp.fit[n] || 0))}">`)).join("")}</div>`;
        P.end += (ph.id ? photoCheckHtml(ph) : "")
          + (ph.id && ph.spec?.v === 2 ? photoGameHtml(ph) : "")
          + `<div class="sc-dlg-end">${ph.id ? `<button type="button" class="btn" id="scPhShare" title="One file to send to a friend with the tracker">Share</button><button type="button" class="btn" id="scPhDel">Remove from My photo Sims</button>` : ""}<button type="button" class="btn primary" id="scPhSave">${ph.id ? "Save" : "Save and add to the scene"}</button></div>`
          + (ph.id ? "" : `<p class="hint">After saving, Put in the game is the next step here, in the same box.</p>`);;
        const TABS = [["face", "Face"], ["col", "Colours"], ["wear", "Hair and clothes"], ["more", "Extras"]];
        if (!TABS.some(t => t[0] === ph.tab)) ph.tab = "face";
        set.innerHTML = `<div class="sc-seg sc-phtabs" role="tablist" aria-label="Settings">${TABS.map(([k, t]) => `<button type="button" class="chip-btn${k === ph.tab ? " on" : ""}" role="tab" id="scPhTab-${k}" data-ph-tab="${k}" aria-selected="${k === ph.tab}" aria-controls="scPhPane-${k}">${t}</button>`).join("")}</div>`
          + TABS.map(([k]) => `<div class="sc-phpane" role="tabpanel" id="scPhPane-${k}" aria-labelledby="scPhTab-${k}"${k === ph.tab ? "" : " hidden"}>${P[k] || `<p class="hint">Nothing here for this photo.</p>`}</div>`).join("")
          + P.end;
        drawColourCrops(set, ph);   // (Phase 4b: the photo's cheek, hair and eye beside the chosen colours)
        steps();
      };
      // (0.62) the face points' moves from the plain head, in the head's own units and axes, for points P (MediaPipe's,
      // on a picture w x h); several face points on one head point: their average
      const movesOf = (map, P, w, h) => {
        const pairs = [];
        for (let k = 0; k < Math.min(468, P.length); k++) if (map.vert[k] >= 0) pairs.push(k);
        if (pairs.length < 40) throw new Error("too few face points matched");
        const Q = pairs.map(k => [P[k].x * w, P[k].y * h, P[k].z * w]), R = pairs.map(k => map.L[k]);
        let laid = lay(Q, R);
        // (B, measuring only: PH.eyeSpan) sized by the outer eye corners (33, 263) instead of every point, so the photo's
        // proportions are read in eye spans, the anthropometry notes' unit (the most reliable span on a photo and a
        // mesh); the average moves it's set against must be read the same way (PH.avgOverride)
        if (PH.eyeSpan && P[33] && P[263] && map.L[33] && map.L[263]) {   // (the corners needn't be matched to head points)
          const d3 = (A, B) => Math.hypot(A[0] - B[0], A[1] - B[1], A[2] - B[2]), pt = q => [q.x * w, q.y * h, q.z * w];
          const sc = d3(laid[0], laid[laid.length - 1]) / (d3(Q[0], Q[Q.length - 1]) || 1);   // (lay's own size: a turn keeps distances)
          const f = d3(map.L[33], map.L[263]) / ((sc * d3(pt(P[33]), pt(P[263]))) || 1);
          const mr = [0, 1, 2].map(i => R.reduce((t, p) => t + p[i], 0) / R.length);
          laid = laid.map(p => p.map((x, i) => mr[i] + f * (x - mr[i])));
        }
        const by = new Map();
        pairs.forEach((k, j) => {
          const d = [(laid[j][0] - R[j][0]) / map.S * map.flip, -(laid[j][2] - R[j][2]) / map.S * map.flip, -(laid[j][1] - R[j][1]) / map.S], v = map.vert[k];
          const was = by.get(v) || [0, 0, 0, 0];
          by.set(v, [was[0] + d[0], was[1] + d[1], was[2] + d[2], was[3] + 1]);
        });
        return new Map([...by].map(([v, s]) => [v, [s[0] / s[3], s[1] / s[3], s[2] / s[3]]]));
      };
      const clip = d => d.map(x => Math.max(-0.99, Math.min(0.99, x)));
      // (0.67, B14) what the fit aims at: the photo's own point moves on the plain Sim head (raw), or, with PH.distinct, what
      // makes this person themselves: the average person's moves for their sex taken off first (photo_average_moves.json,
      // from the tuning portraits), so the Sim starts from the game's own face instead of being pushed towards a human
      // one it can't reach (B13: that push is mostly real anatomy, much of it depth the sliders can't make). Measuring
      // only until people's choices settle it (B12).
      const photoWant = async (map, sex, ph) => {
        const raw = movesOf(map, ph.L, ph.cv.width, ph.cv.height);
        if (!(PH.distinct ?? PHOTO_DISTINCT) || photoFitAge(ph) !== "Adult") return {raw, want: raw, rows: [...raw.keys()]};   // (the averages are for the adult head)
        const avg = PH.avgOverride?.[sex] || (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).then(a => { if (!a?.[sex]) throw new Error("no average moves"); return a; },
                                                                                   e => { PH.avgP = null; throw e; })))[sex];   // (B: PH.avgOverride, measuring only)
        const want = new Map();
        for (const [v, d] of raw) { const a = avg[v]; if (a) want.set(v, d.map((x, i) => x - a[i])); }   // (points the average lacks are left out)
        return {raw, want, rows: [...want.keys()]};
      };
      // (13 Dec 2026, more photos) which way a face in a photo is turned, from the face model's own depth: the line
      // between the cheeks' outer edges (points 234 and 454) as an angle, 0 face on, in drawHead's turn (PH.yawSign:
      // measuring only)
      // The face model reads big turns as less than they are, so its reading is mapped back by what it read on a drawn
      // Sim turned by known angles (13 Dec 2026: 0.25 read as 0.245, 0.5 as 0.445, 0.9 as 0.676, 1.2 as 0.92)
      const YAW_READ = [[0, 0], [0.245, 0.25], [0.445, 0.5], [0.676, 0.9], [0.92, 1.2]];
      const faceYaw = L => {
        if (!L?.[234] || !L?.[454]) return 0;
        const r = (PH.yawSign ?? 1) * Math.atan2(L[454].z - L[234].z, L[454].x - L[234].x), a = Math.abs(r);
        let k = YAW_READ.findIndex(p => p[0] >= a);
        if (k < 1) k = k === 0 ? 1 : YAW_READ.length - 1;
        const [x0, y0] = YAW_READ[k - 1], [x1, y1] = YAW_READ[k];
        return Math.sign(r) * Math.min(1.5, y0 + (a - x0) * (y1 - y0) / (x1 - x0));
      };
      // (13 Dec 2026) the other photos of the same person, each read at its own angle: what its face points ask for
      // (target, less the plain head's own look at that angle and expression: base) and how much each axis counts.
      // A turned face shows depth (how far the nose and chin come forward) that a face-on photo can't, and less of the
      // face's width; so depth counts more the more it's turned, width less. Rows: the face-on photo's.
      const extraViews = async (n, map, sex, rows) => {
        const out = [], mw = PH.moreW ?? 1, dw = PH.depthW ?? 2;
        if (!mw) return out;
        for (const m of ph.more || []) {
          if (!m.L || m.kind === "back" || n !== ph.run) continue;
          const turn = [m.yaw, 0];
          if (m.exprOf !== m.src) { m.expr = PH.moreExpr === false ? ph.expr : await photoExpr(m).catch(() => null); m.exprOf = m.src; }   // (13 Dec 2026: its own expression, a smile in one photo and not another)
          let base = null;
          try {
            const plain = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2};
            const f0 = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(plain))}`);
            const L0 = !f0?.error && (await faceModelOnce()).detect((await drawHead(f0.face, PH_SIZE, {...map.opts, expr: m.expr, turn})).cv).faceLandmarks?.[0];
            if (L0) base = movesOf(map, L0, PH_SIZE, PH_SIZE);
          } catch (e) { console.warn("photo Sim: another photo's angle couldn't be drawn", e); }
          if (!base || n !== ph.run) continue;
          let want;
          try { ({want} = await photoWant(map, sex, {...ph, L: m.L, cv: m.src})); } catch (e) { console.warn("photo Sim: another photo couldn't be read", e); continue; }
          const c2 = Math.cos(m.yaw) ** 2, s2 = 1 - c2, qw = (PH.moreQ ?? PHOTO_MORE_Q) && m.q?.why?.length ? (PH.moreQW ?? 0.5) ** m.q.why.length : 1;   // (a weak photo counts for less)
          const wt = [mw * qw * c2, mw * qw * (c2 + dw * s2), mw * qw];
          out.push({m, turn, base, rows: rows.map(v => { const a = want.get(v), b = base.get(v); return a && b ? a.map((x, i) => x - b[i]) : null; }), wt});
        }
        return out;
      };
      // the face-on photo's moves (a, rows of [x, y, z]) and the other photos' joined, axis by axis by their weights
      const joinViews = (a, views, pick) => a.map((d, j) => d.map((x, i) => {
        let t = x, w = 1;
        for (const vw of views) { const y = pick(vw, j); if (y) { t += vw.wt[i] * y[i]; w += vw.wt[i]; } }
        return t / w;
      }));
      // (0.67, B14 step 3) with PH.carry as well, the distinct fit carried across to the Sims: each slider becomes real
      // Sims' mean plus the person's distinct value times (real Sims' spread / people's spread), times PH.styleGain
      // (photo_average_moves.json's carry table). So gain 1 makes them as unusual among Sims as they are among people,
      // gain 0 is the average Sim, and above 1 is B4's Sims-style face.
      // (0.71) st: the Sims-style face's settings (SIMS_STYLE) instead of the measuring ones in PH
      const carryAcross = async (fit, sex, st = null) => {
        const c = (await PH.avgP)?.carry?.[sex];
        if (!c) throw new Error("no carry table");
        const o = st || {gain: PH.styleGain, fewTop: PH.fewTop, fewPush: PH.fewPush, fewKeep: PH.fewKeep, limit: PH.styleLimit ?? PH.limit};
        const g = o.gain ?? 1, lim = o.limit ?? 1, out = {...fit};
        // fewTop (B4, the artist's way, as the anthropometry session read Rod Humble's Sim): only the few features
        // furthest from people's average (in people's spread, past 1 SD; the three noisy sliders left out) are pushed,
        // each to fewPush of real Sims' spread from their mean; the rest stay at the average Sim.
        const few = o.fewTop ? new Set(Object.entries(c).filter(([k, e]) => !/^uumod(eyesinout|nosenostrilsnarrwide|mouthliprosebudu)$/.test(k) && e[2] > 0)
          .map(([k, e]) => [k, (fit[k] || 0) / e[2]]).filter(([, z]) => Math.abs(z) >= 1)
          .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, o.fewTop).map(([k]) => k)) : null;
        for (const [k, [mean, scale, , gsd]] of Object.entries(c)) {
          // (0.71) fewKeep: the carried face kept, and only the few features pushed further (never less than carried)
          const carried = scale * g * (fit[k] || 0);
          const d = few ? (few.has(k) ? Math.sign(fit[k]) * Math.max(o.fewKeep ? Math.abs(carried) : 0, (o.fewPush ?? 2) * gsd) : (o.fewKeep ? carried : 0)) : carried;
          const v = Math.max(-lim, Math.min(lim, mean + d));
          if (Math.abs(v) >= 1e-3) out[k] = +v.toFixed(4); else delete out[k];
        }
        return out;
      };
      // (0.71) the other way, for a saved photo Sim with no fit to hand: what's distinct about them back from a carried
      // face (exact where nothing was held at the limit; the few pushed features come back as carried ones)
      const uncarry = async (fit, sex, st = null) => {
        const c = (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).then(a => { if (!a?.carry) throw new Error("no carry table"); return a; },
                                                                                        e => { PH.avgP = null; throw e; })))?.carry?.[sex];
        if (!c) throw new Error("no carry table");
        const g = st?.gain ?? 1, out = {...fit};
        for (const [k, [mean, scale]] of Object.entries(c)) {
          if (!(scale * g)) continue;
          const d = ((fit[k] || 0) - mean) / (scale * g);
          if (Math.abs(d) >= 1e-3) out[k] = +d.toFixed(4); else delete out[k];
        }
        return out;
      };
      // (0.62) Find a closer likeness: many slider changes from fit, each drawn as the dialog draws the Sim and kept only
      // if the face recogniser finds it more like the photo and its face points stay as close (within 15%), so it
      // can't wander off the photo's shape to please the recogniser. Gives the best fit found (fit itself if none).
      // (0.63) measured on ten portraits with two face recognisers that don't steer it (OpenCV's SFace and FaceNet), 40
      // tries each: CMA-ES 0.226 / 0.230 against the random changes' 0.204 / 0.203; the head's angle matched first
      // +0.003 / +0.006; 120 tries 0.267 / 0.284. Not kept (the two disagreed, or the change was within the runs'
      // spread: any change to the search's path moves the averages by up to 0.02): sliders to 1.5, face templates,
      // grey, inside the outline only, mirrored and rescaled, face-part outlines, facial hair picked by the recogniser.
      // Throws if the recogniser or the drawing fails; ph.likeness is [before, after], or null when nothing was compared.
      const closer = async (n, tries, fit0, tick = null) => {
        ph.likeness = null;
        const live = () => n === ph.run && box.isConnected;   // (a new photo, or the dialog closed: stop)
        const spec = ph.spec, map = await headMap(spec.sex, photoFitAge(ph)), {want, rows} = await photoWant(map, spec.sex, ph);
        const how = {turn: true, grey: false, oval: false, aug: false, method: "cma", ...(PH.score || {})};
        {
          const lim = PH.limit ?? 1, names = Object.keys(S.photoSliders || fit0).filter(nm => (PH.templates ?? 0) > 0 || !/^[A-Z]/.test(nm));
          const fo = {grey: how.grey, oval: how.oval, aug: how.aug}, want0 = await faceFeatures(ph.src, ph.L, fo), lm = await faceModelOnce();
          if (!want0 || !names.length) return fit0;
          const draw = async (fit, turn) => {
            const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({...spec, acc: undefined, fit, v: ph.fitV ?? spec.v}))}`);   // (0.70c: glasses left off while fitting, so they can't move the face points)
            if (f?.error) throw new Error(f.error);
            const h = await drawHead(f.face, 360, {...map.opts, hair: true, turn, expr: ph.expr});
            return {h, L: lm.detect(h.cv).faceLandmarks?.[0]};
          };
          // (the head's angle in the photo: a few turns tried once, the one whose face points lie best on the photo's)
          let turn = null;
          if (how.turn) {
            const P = ph.L.slice(0, 468).map(q => [q.x * ph.cv.width, q.y * ph.cv.height]);
            const off = L => { const Q = L.slice(0, 468).map(q => [q.x * 360, q.y * 360]), [c, s2, tx, ty] = laySimilar(Q, P), e = Math.hypot(P[33][0] - P[263][0], P[33][1] - P[263][1]) || 1;
              return Q.reduce((t, q, k) => t + Math.hypot(c * q[0] - s2 * q[1] + tx - P[k][0], s2 * q[0] + c * q[1] + ty - P[k][1]), 0) / Q.length / e; };
            let best = Infinity;
            for (const yw of [-0.45, -0.3, -0.15, 0, 0.15, 0.3, 0.45]) for (const pt of [-0.2, 0, 0.2]) {
              if (!live()) return fit0;
              const {L} = await draw(fit0, [yw, pt]);
              const e = L ? off(L) : Infinity;
              if (e < best) { best = e; turn = [yw, pt]; }
            }
            if (turn && !turn[0] && !turn[1]) turn = null;
          }
          const look = async fit => {
            const {h, L} = await draw(fit, turn);
            if (!L) return null;
            let gap = 0;
            if (!turn) {   // (the face points against the photo's, front on: the guard against wandering off its shape)
              const seen = movesOf(map, L, 360, 360);
              let m = 0;
              for (const v of rows) { const a2 = seen.get(v), w = want.get(v); if (a2) { gap += Math.hypot(a2[0] - w[0], a2[2] - w[2]); m++; } }
              gap = m ? gap / m : 9;
            } else {   // (turned: the face points laid on the photo's, in eye spans)
              const P = ph.L.slice(0, 468).map(q => [q.x * ph.cv.width, q.y * ph.cv.height]), Q = L.slice(0, 468).map(q => [q.x * 360, q.y * 360]), [c, s2, tx, ty] = laySimilar(Q, P);
              gap = Q.reduce((t, q, k) => t + Math.hypot(c * q[0] - s2 * q[1] + tx - P[k][0], s2 * q[0] + c * q[1] + ty - P[k][1]), 0) / Q.length / (Math.hypot(P[33][0] - P[263][0], P[33][1] - P[263][1]) || 1);
            }
            return {alike: faceAlike(want0, await faceFeatures(asSeen(h.cv), asSeenPts(L), fo)), gap};   // (0.72c: as a camera sees the Sim)
          };
          // (0.67) each slider kept within that many of real Sims' spreads (the carry table) of where the search started,
          // so it can only refine the face it was given. (Round 3 of people's choices, 9 Dec: held within one spread beat
          // the free search 22 to 5, so the button holds it; PH.searchHold 0 is the free search, for measuring.)
          const holdBy = PH.searchHold ?? PHOTO_SEARCH_HOLD;
          const sdOf = holdBy > 0 ? (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).then(a => { if (!a?.carry) throw new Error("no carry table"); return a; },
                                                                                       e => { PH.avgP = null; throw e; })).catch(() => null))?.carry?.[spec.sex] : null;
          if (holdBy > 0 && !sdOf) return fit0;   // (the table couldn't be read: no search rather than a free one)
          const hold = sdOf ? Object.fromEntries(Object.entries(sdOf).map(([k, e]) => [k, [(fit0[k] || 0) - holdBy * e[3], (fit0[k] || 0) + holdBy * e[3]]])) : null;
          const clampFit = fit => { for (const nm of Object.keys(fit)) { const tpl = /^[A-Z]/.test(nm), h = hold?.[nm];
            let v = Math.max(tpl ? 0 : -lim, Math.min(tpl ? 1 : lim, fit[nm]));
            if (h) v = Math.max(h[0], Math.min(h[1], v));
            fit[nm] = Math.round(v * 1e4) / 1e4; } return fit; };
          const start = await look(fit0);
          if (!start) return fit0;   // (no face found on the drawn Sim: nothing to compare against)
          let best = {fit: {...fit0}, ...start};
          const gap0 = best.gap, from = best.alike, guard = how.guard !== false, ok = r2 => r2 && (!guard || r2.gap <= gap0 * 1.15);   // (guard off: the bench's cheat upper bound only)
          let seed = 1 + (ph.L.length * 7919 + Math.round(ph.L[1].x * 1e6) + 104729 * (PH.seed || 0)) % 2147483646;   // (PH.seed: the bench's other seeds)   // (the same photo always searches the same way)
          const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
          const gauss = () => { const u = Math.max(1e-9, rnd()), v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
          if (how.method === "cma") {
            // separable CMA-ES (Ros and Hansen 2008): a population each round round the mean, each slider's own spread
            // learned from the better half; the guard counts as a penalty
            const D = names.length, lam = 4 + Math.floor(3 * Math.log(D)), mu = lam >> 1;
            const w = Array.from({length: mu}, (_, i) => Math.log(mu + 0.5) - Math.log(i + 1)), ws = w.reduce((t, x) => t + x, 0), wn = w.map(x => x / ws), mueff = 1 / wn.reduce((t, x) => t + x * x, 0);
            const cs = (mueff + 2) / (D + mueff + 5), ds = 1 + cs + 2 * Math.max(0, Math.sqrt((mueff - 1) / (D + 1)) - 1), cc = 4 / (D + 4), c1 = 2 / ((D + 1.3) ** 2 + mueff) * (D + 2) / 3;
            const cmu = Math.min(1 - c1, 2 * (mueff - 2 + 1 / mueff) / ((D + 2) ** 2 + mueff) * (D + 2) / 3), chi = Math.sqrt(D) * (1 - 1 / (4 * D) + 1 / (21 * D * D));
            let m = names.map(nm => best.fit[nm] || 0), sig = PH.searchSig ?? 0.2;
            const C = new Float64Array(D).fill(1), pc = new Float64Array(D), ps = new Float64Array(D);
            for (let used = 0; used < tries && live();) {
              const pop = [];
              for (let k = 0; k < lam && used < tries && live(); k++, used++) {
                const z = names.map(() => gauss()), x = m.map((v, i) => v + sig * Math.sqrt(C[i]) * z[i]);
                const fit = clampFit({...best.fit, ...Object.fromEntries(names.map((nm, i) => [nm, x[i]]))});
                const r2 = await look(fit), score = r2 ? r2.alike - (guard ? 4 * Math.max(0, r2.gap - gap0 * 1.15) : 0) : -9;
                // (the step as drawn, before holding the sliders in range: measured that way; the textbook's clamped
                // step and generation count changed the path and came out mixed, 0.278 / 0.260 against 0.267 / 0.284)
                pop.push({z, x: names.map(nm => fit[nm]), score});
                if (ok(r2) && r2.alike > best.alike) best = {fit, ...r2};
                tick?.(used + 1, tries);
              }
              if (pop.length < mu) break;
              pop.sort((p, q) => q.score - p.score);
              const old = m;
              m = names.map((_, i) => pop.slice(0, mu).reduce((t, p, j) => t + wn[j] * p.x[i], 0));
              const zm = names.map((_, i) => pop.slice(0, mu).reduce((t, p, j) => t + wn[j] * p.z[i], 0));
              for (let i = 0; i < D; i++) ps[i] = (1 - cs) * ps[i] + Math.sqrt(cs * (2 - cs) * mueff) * zm[i];
              const psn = Math.hypot(...ps), hs = psn / Math.sqrt(1 - (1 - cs) ** (2 * (used / lam + 1))) < (1.4 + 2 / (D + 1)) * chi ? 1 : 0;
              for (let i = 0; i < D; i++) {
                pc[i] = (1 - cc) * pc[i] + hs * Math.sqrt(cc * (2 - cc) * mueff) * (m[i] - old[i]) / sig;
                C[i] = (1 - c1 - cmu) * C[i] + c1 * pc[i] * pc[i] + cmu * pop.slice(0, mu).reduce((t, p, j) => t + wn[j] * ((p.x[i] - old[i]) / sig) ** 2, 0);
              }
              sig *= Math.exp((cs / ds) * (psn / chi - 1));
              sig = Math.max(0.02, Math.min(0.6, sig));
            }
          } else {
            for (let t = 0; t < tries && live(); t++) {
              const fit = {...best.fit}, step = 0.3 - 0.2 * t / tries;
              for (let j = 0, many = 1 + Math.floor(rnd() * 3); j < many; j++) {
                const nm = names[Math.floor(rnd() * names.length)];
                fit[nm] = (fit[nm] || 0) + (rnd() * 2 - 1) * step;
              }
              const r2 = await look(clampFit(fit));
              if (ok(r2) && r2.alike > best.alike) best = {fit, ...r2};
              tick?.(t + 1, tries);
            }
          }
          ph.likeness = [from, best.alike];
          return Object.fromEntries(Object.entries(best.fit).filter(([, v]) => Math.abs(v) >= 1e-4));
        }
      };
      // (0.67, B1, the cheap baseline) The photo's smile and open mouth from MediaPipe's face shapes; the mouth and chin
      // points then count for less in the fit (1 - PH.smile x the larger of the two), so a smile doesn't become wide-mouth
      // and jaw sliders. Off (null) while PH.smile is 0 or the face isn't found again.
      // the photo's face shapes (MediaPipe's 52), once a photo and face; null if the face isn't found again
      const photoShapes = async (o = ph) => {   // (13 Dec 2026: o, another photo of theirs, each read for its own expression)
        if (o.bsSrc === o.src && o.bsPick === o.pick) return o.bs;   // (0.72c: keyed on the photo itself, not its name as text)
        let bs = null;
        try {   // (on a square round the face already found, as findFaces looks again: a small face in a full-length photo is found there)
          const fm = await (PH.fmP ||= faceMoveModel().catch(e => { PH.fmP = null; throw e; })), W = o.src.width, H = o.src.height;
          const xs = o.L.slice(0, 468).map(q => q.x * W), ys = o.L.slice(0, 468).map(q => q.y * H);
          const side = 1.8 * Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 8);
          const x0 = (Math.max(...xs) + Math.min(...xs)) / 2 - side / 2, y0 = (Math.max(...ys) + Math.min(...ys)) / 2 - side / 2;
          const crop = document.createElement("canvas"); crop.width = crop.height = 512;
          const g = crop.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, 512, 512); g.drawImage(o.src, x0, y0, side, side, 0, 0, 512, 512);   // (the photo, not the dialog's copy with face boxes drawn on it)
          const r = fm.detect(crop), L = r.faceLandmarks?.[0];
          const near = L && Math.hypot(x0 + L[1].x * side - o.L[1].x * W, y0 + L[1].y * side - o.L[1].y * H) < 0.1 * side;   // (the same face: nose tips close)
          if (near) bs = Object.fromEntries((r.faceBlendshapes?.[0]?.categories || []).map(c => [c.categoryName, c.score]));
        } catch (e) { console.warn("face shapes:", e); }
        o.bsSrc = o.src; o.bsPick = o.pick; o.bs = bs;
        return bs;
      };
      // (0.67, B1) the photo's expression as the game's blend shapes (faceFrom, without where they look), scaled by
      // PH.expr; null when off or not found. The fit then takes the expression's own moves off the photo's, and the
      // rounds and the likeness search draw the Sim wearing it, so a smile isn't fitted as face shape. Saved neutral.
      const photoExpr = async (o = ph) => {
        const amt = PH.expr ?? PHOTO_EXPR;
        if (!(amt > 0)) return null;
        const bs = await photoShapes(o);
        if (!bs) return null;
        const w = faceFrom(bs), out = {};
        for (const [k, v] of Object.entries(w)) if (!/^look_/.test(k) && Math.abs(v * amt) >= 0.02) out[k] = v * amt;
        return Object.keys(out).length ? out : null;
      };
      const smileWeights = async (map, rows, n) => {
        if (!(PH.smile > 0)) return null;
        const bs = await photoShapes();
        if (!bs || n !== ph.run) return null;
        const e = Math.max(bs.mouthSmileLeft || 0, bs.mouthSmileRight || 0, bs.jawOpen || 0);
        ph.smileSeen = +e.toFixed(3);
        const keep = Math.max(0, 1 - PH.smile * e), low = new Set();
        for (const k of MOUTH_POINTS) if (map.vert[k] >= 0) low.add(map.vert[k]);
        return rows.map(v => low.has(v) ? +keep.toFixed(3) : 1);
      };
      // (0.67a, the ground-truth finding) The face model's points follow a Sim's true face shape only weakly (slope 0.0-0.4,
      // R^2 mostly under 0.3 on 16 drawn game Sims), so moves read from them and fitted as head-point moves lose most of
      // the shape. Instead each slider's effect is measured as the face model sees it: the plain head drawn with the
      // slider at +1 and at -1, its points found, their moves kept per head point. The fit then matches the photo's
      // points with those, so both sides are seen through the same model. Once per sex a session (about 80 drawings).
      const lmBasis = async (sex, map, n) => {
        const key = sex + "|" + JSON.stringify(map.opts);
        if (PH.lmb?.key === key) return PH.lmb;
        const lm = await faceModelOnce(), names = Object.keys(S.photoSliders || {}).filter(nm => !/^[A-Z]/.test(nm));
        const seenAt = async fit => {
          const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({name: "", sex, fit, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2}))}`);
          if (f?.error) throw new Error(f.error);
          const L = lm.detect((await drawHead(f.face, PH_SIZE, map.opts)).cv).faceLandmarks?.[0];
          return L ? movesOf(map, L, PH_SIZE, PH_SIZE) : null;
        };
        const base = await seenAt({});
        if (!base) throw new Error("the face model couldn't find the plain head");
        const cols = {};
        for (const nm of names) {
          if (n !== undefined && n !== ph.run) return null;
          const one = [];
          for (const sgn of [1, -1]) {
            const s = await seenAt({[nm]: sgn});
            one.push(s ? new Map([...base].map(([v, b]) => [v, (s.get(v) || b).map((x, i) => x - b[i])])) : null);
          }
          if (one[0] && one[1]) cols[nm] = one;
        }
        return (PH.lmb = {key, names: Object.keys(cols), cols, base});
      };
      // the sliders (-lim..lim) whose seen moves best make target t (per row), each side its own column; a ridge on the
      // values (PH.lmRidge times the columns' mean strength); w: per-row weights, wz: the depth's weight
      const lmSolve = (B, rows, t, w, start = {}) => {
        const lim = PH.limit ?? 1, wz = 0.3, W = [1, wz, 1], D = B.names.length;
        const col = (nm, s) => rows.flatMap(v => B.cols[nm][s].get(v) || [0, 0, 0]);
        const P = B.names.map(nm => col(nm, 0)), N = B.names.map(nm => col(nm, 1));
        const wt = rows.flatMap((v, j) => W.map(a => a * (w ? w[j] : 1))), T = rows.flatMap((v, j) => t[j]);
        const dot = (a, b) => a.reduce((s, x, k) => s + wt[k] * x * b[k], 0);
        const pp = P.map(a => dot(a, a)), nn = N.map(a => dot(a, a));
        const lam = (PH.lmRidge ?? 0.02) * (pp.concat(nn).reduce((s, x) => s + x, 0) / (2 * D) || 1);
        const c = B.names.map(nm => Math.max(-lim, Math.min(lim, start[nm] || 0))), r = T.slice();
        const add = (i, x, sg) => { if (!x) return; const a = x > 0 ? P[i] : N[i], m = Math.abs(x) * sg; for (let k = 0; k < r.length; k++) r[k] -= m * a[k]; };
        c.forEach((x, i) => add(i, x, 1));
        for (let it = 0; it < 200; it++) {
          let moved = 0;
          for (let i = 0; i < D; i++) {
            add(i, c[i], -1);   // (its own share back in)
            const up = Math.min(lim, Math.max(0, dot(P[i], r) / (pp[i] + lam))), dn = Math.min(lim, Math.max(0, dot(N[i], r) / (nn[i] + lam)));
            const cu = -2 * up * dot(P[i], r) + up * up * (pp[i] + lam), cd = -2 * dn * dot(N[i], r) + dn * dn * (nn[i] + lam);
            const x = cu <= cd ? up : -dn;
            moved = Math.max(moved, Math.abs(x - c[i]));
            c[i] = x; add(i, x, 1);
          }
          if (moved < 1e-4) break;
        }
        const out = {};
        B.names.forEach((nm, i) => { if (Math.abs(c[i]) >= 1e-3) out[nm] = Math.round(c[i] * 1e4) / 1e4; });
        return out;
      };
      // what the columns predict for fit c, per row
      const lmPredict = (B, rows, fit) => rows.map(v => { const d = [0, 0, 0]; for (const [nm, x] of Object.entries(fit)) { const a = B.cols[nm]?.[x > 0 ? 0 : 1]?.get(v); if (a) for (let i = 0; i < 3; i++) d[i] += Math.abs(x) * a[i]; } return d; });
      const fitSeen = async (n, sex, map, want, rows, first, w) => {
        const B = await lmBasis(sex, map, n);
        if (!B || n !== ph.run) return null;
        let fit = lmSolve(B, rows, first, w);   // (first: the photo's moves less its expression's)
        const lm = await faceModelOnce();
        for (let r = 0; r < (PH.rounds ?? 3) && n === ph.run; r++) {   // (drawn, seen and corrected: the columns are only a straight-line guess)
          const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({name: "", sex, fit, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2}))}`);
          if (f?.error) break;
          const L = lm.detect((await drawHead(f.face, PH_SIZE, {...map.opts, expr: ph.expr})).cv).faceLandmarks?.[0];
          if (!L) break;
          const seen = movesOf(map, L, PH_SIZE, PH_SIZE), pred = lmPredict(B, rows, fit);
          let off = 0, all = 0;
          const t = rows.map((v, j) => { const s2 = seen.get(v) || [0, 0, 0], a = want.get(v); return a.map((x, i) => { off += (x - s2[i]) ** 2; all += x * x; return pred[j][i] + x - s2[i]; }); });
          PH.stats.drawn = all > 0 ? +Math.sqrt(off / all).toFixed(4) : null;
          fit = lmSolve(B, rows, t, w, fit);
        }
        return fit;
      };
      // (0.67a) the learned mapping from the face points to the sliders (face_points_model.json, made by
      // tools\make_face_points_model.py from drawn faces): the points laid on the plain head's (turn, size and place
      // taken out), their moves scaled as in training, times the weights. PH.pmodel: the file, once a session. Measuring only:
      // the file is made locally on a scratch tracker and isn't in the repo (see studio\STAGE_LEDGER.md, 0.67a).
      const pointsModel = async () => PH.pmodel ||= (async () => {
        const r = await fetch("/studio/face_points_model.json");
        if (!r.ok) throw new Error("the face points model isn't there");
        const j = await r.json(), f32 = b => { const s = atob(b), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return new Float32Array(u.buffer); };
        for (const k of Object.keys(j.sexes)) for (const a of ["ref", "mx", "sx", "my", "W"]) j.sexes[k][a] = f32(j.sexes[k][a]);
        return j;
      })();
      const pointsFeatures = (M, P) => {   // (M: one sex's model; P: points in pixels, [x, y, z] each)
        const n = M.ref.length / 3, R = Array.from({length: n}, (_, k) => [M.ref[3 * k], M.ref[3 * k + 1], M.ref[3 * k + 2]]);
        const laid = lay(P.slice(0, n), R), x = new Float32Array(3 * n);
        for (let k = 0; k < n; k++) for (let i = 0; i < 3; i++) x[3 * k + i] = (laid[k][i] - R[k][i] - M.mx[3 * k + i]) / M.sx[3 * k + i];
        return x;
      };
      const pointsApply = (M, x, base) => {   // (sliders: base + W x; base: M.my for a first guess, or a fit to correct)
        const D = M.names.length, F = x.length, out = {}, lim = PH.limit ?? 1;
        for (let d = 0; d < D; d++) {
          let v = base[d];
          for (let f = 0; f < F; f++) v += M.W[f * D + d] * x[f];
          out[M.names[d]] = Math.round(Math.max(-lim, Math.min(lim, v)) * 1e4) / 1e4;
        }
        return out;
      };
      const fitPoints = async (n, sex) => {
        const J = await pointsModel(), M = J.sexes[sex];
        if (!M || n !== ph.run) return null;
        const P = ph.L.map(q => [q.x * ph.cv.width, q.y * ph.cv.height, q.z * ph.cv.width]), x0 = pointsFeatures(M, P);
        let fit = pointsApply(M, x0, M.my);
        const lm = await faceModelOnce(), map = await headMap(sex, photoFitAge(ph));
        for (let r = 0; r < (PH.pointRounds ?? 0) && n === ph.run; r++) {   // (drawn, seen and corrected: the change in the points, through the same weights)
          const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({name: "", sex, fit, tone: ph.spec.tone, eye: ph.spec.eye, brow: "combed", hair: ph.spec.hair, v: 2}))}`);
          if (f?.error) break;
          const L = lm.detect((await drawHead(f.face, PH_SIZE, {...map.opts, hair: true, expr: ph.expr})).cv).faceLandmarks?.[0];
          if (!L) break;
          const xs = pointsFeatures(M, L.map(q => [q.x * PH_SIZE, q.y * PH_SIZE, q.z * PH_SIZE])), dx = x0.map((v, i) => (v - xs[i]) * (PH.pointGain ?? 1));
          fit = pointsApply(M, dx, M.names.map(nm => fit[nm] || 0));
        }
        return Object.fromEntries(Object.entries(fit).filter(([, v]) => Math.abs(v) >= 1e-3));
      };
      const fitNow = async (n = ph.run) => {
        ph.fitV = undefined;   // (a fit left unfinished doesn't decide how the next tries are drawn)
        const sex = ph.spec.sex, spec = ph.spec, map = await headMap(sex, photoFitAge(ph));
        if (n !== ph.run) return;
        const {raw, want, rows} = await photoWant(map, sex, ph);
        let ask = rows.map(v => clip(want.get(v)));
        const w = await smileWeights(map, rows, n);   // (0.67, B1: a smiling or open mouth counts for less; null when off)
        const expr = await photoExpr();
        ph.expr = expr;   // (the likeness search draws with it too)
        if (n !== ph.run) return;
        if (expr) {   // (what the expression alone moves on the plain head, as the face model sees it, taken off the photo's moves)
          const plain0 = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2};
          const f0 = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(plain0))}`);
          if (n !== ph.run) return;
          const L0 = !f0?.error && (await faceModelOnce()).detect((await drawHead(f0.face, PH_SIZE, {...map.opts, expr})).cv).faceLandmarks?.[0];
          if (L0) {
            const ex = movesOf(map, L0, PH_SIZE, PH_SIZE);
            ask = rows.map((v, j) => clip(want.get(v).map((x, i) => x - (ex.get(v) || [0, 0, 0])[i])));
            ph.exprMoves = ex;
          }
        } else ph.exprMoves = null;
        const views = (ph.more || []).length ? await extraViews(n, map, sex, rows) : [];   // (13 Dec 2026: the other photos)
        if (n !== ph.run) return;
        if (views.length) ask = joinViews(ask, views, (vw, j) => vw.rows[j]).map(clip);
        PH.views = views.length;
        const wb = w ? {w} : {};
        if (PH.lmAim && !PH.lmReg && !PH.lmFit) {   // (0.67a: each slider held towards the learned mapping's guess instead of 0; measuring for now)
          const g = await fitPoints(n, sex);
          if (n !== ph.run) return;
          if (g) { const k = PH.aimGain ?? 1; wb.aim = Object.fromEntries(Object.entries(g).map(([nm, v]) => [nm, +(v * k).toFixed(4)])); wb.aimHold = PH.lmAim; }
        }
        let got = null;
        if (PH.lmReg) {   // (0.67a: the learned mapping from the face points; measuring for now)
          PH.stats = {resid0: null, expr: ph.expr ? Object.keys(ph.expr).length : 0, moves: {rows, want: rows.map(v => raw.get(v).map(x => +x.toFixed(5)))},
                      L: ph.L.map(q => [+(q.x * ph.cv.width).toFixed(2), +(q.y * ph.cv.height).toFixed(2), +(q.z * ph.cv.width).toFixed(2)])};
          const fit = await fitPoints(n, sex);
          if (n !== ph.run || !fit) return;
          got = {fit, v: 2};
        } else if (PH.lmFit) {   // (0.67a: fitted through the face model's own view of each slider; measuring for now)
          PH.stats = {resid0: null, expr: ph.expr ? Object.keys(ph.expr).length : 0, moves: {rows, want: rows.map(v => raw.get(v).map(x => +x.toFixed(5)))}};
          const fit = await fitSeen(n, sex, map, want, rows, ask, w);
          if (n !== ph.run || !fit) return;
          got = {fit, v: 2};
        }
        got = got || await api("/api/studio/photo/fit", {sex, age: photoFitAge(ph), rows, d: ask, wz: 0.3, strength: ph.strength, limit: PH.limit ?? 1, templates: PH.templates ?? 0, ...wb});
        if (!PH.lmFit && !PH.lmReg) PH.stats = {resid0: got?.resid ?? null, expr: ph.expr ? Object.keys(ph.expr).length : 0,   // (0.67a: the bench's loss breakdown;
                    moves: {rows, want: rows.map(v => raw.get(v).map(x => +x.toFixed(5))),      // the moves seen, for the ground-truth test;
                            ...(ph.exprMoves ? {ex: rows.map(v => (ph.exprMoves.get(v) || [0, 0, 0]).map(x => +x.toFixed(5)))} : {})},   // 0.67 B1: the expression's own, taken off)
                    L: ph.L.map(q => [+(q.x * ph.cv.width).toFixed(2), +(q.y * ph.cv.height).toFixed(2), +(q.z * ph.cv.width).toFixed(2)])};
        if (got?.error) throw new Error(got.error);
        if (n !== ph.run) return;
        const fv = got.v === 2 ? 2 : 1;   // (0.64: which face model the fit is in; the photo Sim keeps it, and it's drawn with it)
        ph.fitV = fv;   // (until the fit is the photo Sim's: the likeness search draws its tries with it)
        // (0.62) draw, compare and adjust: the face model sees only part of a slider's change on the game's head (about
        // half, more for some, less for others), so the fitted head is drawn, its points found as the photo's were,
        // and what's still off is asked for again, a few rounds. Its target is the photo's own moves as the face model
        // saw them, scaled by How closely to follow the photo (150%, the default, is the photo as it is).
        const rounds = PH.rounds ?? 3;   // (3: measured on ten portraits, the face recogniser 0.178 to 0.194 on average; more rounds settle at the same)
        if (rounds > 0 && !PH.lmFit && !PH.lmReg) {
          const k = ph.strength / 1.5, lm = await faceModelOnce();
          ask = ask.map(d => d.map(x => x * ph.strength));
          // (0.67, B11: with PH.bestRound, on by default, each round's fit is drawn and the one whose drawn face came
          // closest to what was asked is kept, one more drawing at the end for the last; on heads where the face model
          // barely sees a slider's change (girls' and teen girls' heads) the rounds otherwise keep asking for more until
          // sliders sit at their ends)
          const keepBest = PH.bestRound ?? true;
          let best = null;
          try { for (let r = 0; r < rounds + (keepBest ? 1 : 0) && n === ph.run; r++) {
            const plain = {name: "", sex, fit: got.fit || {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: fv};
            const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(plain))}`);
            if (f?.error || n !== ph.run) break;
            const h = await drawHead(f.face, PH_SIZE, {...map.opts, expr: ph.expr}), L = lm.detect(h.cv).faceLandmarks?.[0];
            if (!L) break;
            const seen = movesOf(map, L, PH_SIZE, PH_SIZE);   // (with the photo's expression on, as in the photo)
            // (13 Dec 2026) each other photo's angle drawn too, and what's still off there joined with the face-on photo's
            const vseen = [];
            for (const vw of views) {
              const Lv = lm.detect((await drawHead(f.face, PH_SIZE, {...map.opts, expr: vw.m.expr, turn: vw.turn})).cv).faceLandmarks?.[0];
              vseen.push(Lv ? movesOf(map, Lv, PH_SIZE, PH_SIZE) : null);
            }
            if (n !== ph.run) break;
            const off0 = rows.map(v => { const s2 = seen.get(v) || [0, 0, 0], w = want.get(v); return [0, 1, 2].map(i => k * w[i] - s2[i]); });
            const offs = views.length ? joinViews(off0, views, (vw, j) => { const sv = vseen[views.indexOf(vw)], t = vw.rows[j], v = rows[j], s2 = sv?.get(v), b2 = vw.base.get(v);
                                                                               return sv && t && s2 && b2 ? t.map((x, i) => k * x - (s2[i] - b2[i])) : null; }) : off0;
            { let off = 0, all = 0; rows.forEach((v, j) => { const w = want.get(v); for (let i = 0; i < 3; i++) { off += offs[j][i] ** 2; all += (k * w[i]) ** 2; } });
              PH.stats.drawn = all > 0 ? +Math.sqrt(off / all).toFixed(4) : null; }   // (how far the drawn face's points are from what was asked, this round)
            if (keepBest && PH.stats.drawn != null && (!best || PH.stats.drawn < best.drawn)) best = {got, drawn: PH.stats.drawn, round: r};
            if (r === rounds) break;   // (the last drawing only judges the last round's fit)
            ask = rows.map((v, j) => ask[j].map((x, i) => Math.max(-0.99 * ph.strength, Math.min(0.99 * ph.strength, x + (PH.gain ?? 1) * offs[j][i]))));
            // (sent as the first fit was, so a move can go as far: the server holds each within -1..1, then scales)
            const next = await api("/api/studio/photo/fit", {sex, age: photoFitAge(ph), rows, d: ask.map(d => d.map(x => x / ph.strength)), wz: 0.3, strength: ph.strength, limit: PH.limit ?? 1, templates: PH.templates ?? 0, ...wb});
            if (next?.error) break;
            got = next;
            PH.stats.resid = next.resid ?? null;
          } } catch (e) { console.warn("photo Sim: a round of adjusting failed, the fit before it is kept", e); }
          if (best && best.got !== got) { got = best.got; PH.stats.resid = got.resid ?? PH.stats.resid; }
          if (best) { PH.stats.drawn = best.drawn; PH.stats.bestRound = best.round; }
        }
        if ((PH.distinct ?? PHOTO_DISTINCT) && (PH.carry ?? PHOTO_CARRY) && photoFitAge(ph) === "Adult" && n === ph.run) {
          ph.distinctFit = {...(got.fit || {})};   // (0.71: kept, so the Sims-style face can be ticked on and off without fitting again)
          got = {...got, fit: await carryAcross(got.fit || {}, sex, ph.sims && !PH.styleGain && !PH.fewTop ? SIMS_STYLE : null)};
          ph.carriedFit = got.fit;   // (0.74: the face as carried across; anything changed after it is kept when Sims-style is ticked)
        }
        if ((PH.tries ?? 0) > 0 && n === ph.run) {   // (the measuring runs)
          try { got = {fit: await closer(n, PH.tries, got.fit || {})}; } catch (e) { console.warn("photo Sim: the likeness search failed, the fit before it is kept", e); }
        }
        if (n === ph.run) { spec.fit = got.fit || {}; spec.v = fv; ph.fitV = undefined; }   // (0.64: a fresh fit's model, whatever the photo Sim was before)
      };
      const run = async () => {
        if (!ph.cv) return;
        const n = ++ph.run;
        set.inert = true;   // (0.74: the old settings can't be saved or moved while the new fit is made)
        prog.textContent = "Finding the faces (the first time takes a few seconds)…";
        try {
          if (!ph.faces) {
            const src = ph.src, got = await findFaces(src);
            if (n !== ph.run || src !== ph.src) return;   // (another photo chosen meanwhile)
            ph.faces = got; ph.pick = 0;
          }
          if (n !== ph.run) return;
          if (!ph.faces.length) { ph.spec = null; set.innerHTML = ""; set.inert = false; drawFaces(); prog.textContent = "Couldn't find a face in that photo: none is clear enough. Try another where the face can be seen."; return; }
          ph.L = ph.faces[ph.pick].L;
          if (ph.qFor !== ph.L) { ph.qFor = ph.L; ph.q = await photoQuality({src: ph.src, L: ph.L}).catch(() => null); if (n !== ph.run) return; }   // (Phase 4b: for the best-lit photo's colours)
          drawFaces();
          if (!ph.sexTouched && ph.sexFor !== ph.L) {   // (13 Dec 2026: Sex guessed from the face, until they choose it)
            ph.sexFor = ph.L;
            const g = await guessSex(ph.src, ph.L).catch(er => { console.warn("sex guess:", er); return null; });
            if (n !== ph.run) return;
            const sel = box.querySelector("#scPhSex");
            if (sel && g) { sel.value = g.sex; sel.title = "Guessed from the photo: change it if it's wrong"; }
          }
          const sex = box.querySelector("#scPhSex")?.value || ph.spec?.sex || "f", custom = await customLoad(sex, ph.age || "Adult"), lead = colourLead();
          const col = await photoColours(lead.src, lead.L, custom, {ref: lead.src === ph.src ? ph.ref : null, sex, age: ph.age});
          if (n !== ph.run) return;
          ph.codes = col.codes; ph.look = col.look; ph.lookHair = null; ph.hairGap = col.raw.hairGap; ph.leadSrc = lead.src; ph.leadL = lead.L; ph.leadName = lead.src === ph.src ? "" : lead.name || "another photo";
          ph.spec = {name: ph.spec?.name || ph.raw || "A photo Sim", sex, age: ph.age, fit: {}, tone: col.tone, eye: col.eye, brow: "combed", hair: col.hair, style: "", sname: "", outfit: "", oname: "", ...col.custom};
          if (!MAKEUP) await makeupTable();
          if (n !== ph.run) return;
          const lip = suggestLipstick(makeupColours(ph.src, ph.L), sex, ph.age);   // (0.70: lipstick, when the photo clearly shows some)
          if (lip) ph.spec.makeup = {lipstick: lip};
          const beard = suggestBeard(makeupColours(ph.src, ph.L), sex, ph.age);   // (0.70: facial hair, when the jaw clearly shows some)
          if (beard) ph.spec.beard = beard;
          if (!ACC) await accTable();
          const gl = await glassesFrom(ph.src, ph.L).catch(er => { console.warn("glasses:", er); return null; });   // (0.70c: offered once ticked)
          if (n !== ph.run) return;
          ph.glasses = gl;
          if (ph.accOn && ph.glasses) ph.spec.acc = {glasses: (PH.glassesLook || GLASSES_LOOK)[ph.glasses]};
          if (PH.marksOn ?? PHOTO_MARKS) {   // (Phase 2, 2.5: skin marks, each listed with a tick box)
            const mk = await photoMarks(ph).catch(er => { console.warn("skin marks:", er); return []; });
            if (n !== ph.run) return;
            ph.marksLooked = true;
            if (mk.length) ph.spec.marks = mk; else delete ph.spec.marks;
          }
          ph.styles = null; ph.outfits = null;
          prog.textContent = "Fitting the game's face sliders…";
          await fitNow(n);
          if (n !== ph.run) return;
          // (0.63) then the likeness search, on a new photo only (moving How closely to follow the photo fits again
          // without it, which is how it's undone); the measuring runs choose their own tries
          if (PH.tries === undefined && PHOTO_AUTO_SEARCH) {
            prog.textContent = "Looking for a closer likeness…";
            const was = ph.spec.fit;
            ph.finding = true;   // (Find a closer likeness waits for this one)
            try {
              const fit = await closer(n, LIKENESS_TRIES, {...was}, (k, all) => { if (n === ph.run) prog.textContent = `Looking for a closer likeness: ${Math.round(100 * k / all)}%`; });
              if (n !== ph.run) return;
              if (ph.likeness && ph.likeness[1] > ph.likeness[0] && ph.spec.fit === was) ph.spec.fit = fit;
            } catch (e) { console.warn("photo Sim: the likeness search failed, the fit before it is kept", e); }
            finally { if (n === ph.run) ph.finding = false; }
          }
          if (PH.browPick ?? PHOTO_BROW_PICK) {   // (Phase 4b, item 8: the brows most like the photo's, on the face as fitted)
            prog.textContent = "Matching the brows…";
            const br = await photoBrow(ph).catch(er => { console.warn("brows:", er); return null; });
            if (n !== ph.run) return;
            ph.browRead = br;
            if (br && !ph.spec.cmk?.brows) ph.spec.brow = br.brow;
          }
          prog.textContent = (ph.faces.length > 1 ? `${ph.faces.length} faces found: click another on the photo to use it. ` : "")
            + (col.grey && ph.age !== "Elder" && box.querySelector("#scPhAge") ? "The hair looks grey: choose Elder under Age for an older face and grey hair." : "Change anything in the settings.");
          settings(); show();
        } catch (e) {
          if (n === ph.run) { ph.spec = null; set.innerHTML = ""; set.inert = false; prog.textContent = `Couldn't make the face: ${why(e, "the face model didn't start")}. Try again.`; }   // (0.74: a half-made face can't be saved)
          console.warn("photo Sim:", e);
        }
      };
      const fin = box.querySelector("#scPhIn");
      box.querySelector("#scPhFile")?.addEventListener("click", () => fin.click());
      fin?.addEventListener("change", () => { const f = fin.files[0]; fin.value = ""; if (f) useFile(f); });
      // (Part 7) a photo dropped on its box
      const drop = box.querySelector("#scPhPhotoBox");
      if (drop && !edit) {
        drop.addEventListener("dragover", e => { if ([...(e.dataTransfer?.types || [])].includes("Files")) { e.preventDefault(); drop.classList.add("over"); } });
        drop.addEventListener("dragleave", () => drop.classList.remove("over"));
        drop.addEventListener("drop", e => { e.preventDefault(); drop.classList.remove("over"); const f = e.dataTransfer?.files?.[0]; if (f) useFile(f); });
      }
      const useFile = async f => {
        if (f.size > 25e6) return toast("Couldn't use that photo: it's bigger than 25 MB. Try a smaller one.", true);
        if (/\.(heic|heif)$/i.test(f.name) || /hei[cf]/i.test(f.type)) return toast("Couldn't use that photo: HEIC photos (from iPhones) can't be opened here. Save it as a JPEG and try again.", true);
        let bmp;
        try { bmp = await createImageBitmap(f, {imageOrientation: "from-image"}); } catch { return toast("Couldn't use that photo: this window can't open it. Try a JPEG or PNG.", true); }
        const k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), cv = box.querySelector("#scPhPhoto"), src = document.createElement("canvas");
        src.width = cv.width = Math.round(bmp.width * k); src.height = cv.height = Math.round(bmp.height * k);
        src.getContext("2d").drawImage(bmp, 0, 0, src.width, src.height); bmp.close?.();
        ph.src = src; ph.cv = cv; ph.faces = null; ph.raw = f.name.replace(/\.[^.]+$/, "").slice(0, 60); ph.ref = null; ph.refPick = false; ph.q = null;
        box.querySelector("#scPhKeepRow").hidden = false;   // (0.49: a photo to keep, if they want)
        drawFaces(); photosHtml(); run();
      };
      // (13 Dec 2026) the other photos, listed under the first: a small picture of each, its angle (found from the face,
      // which they can change), and which photo the hairstyle and clothes are looked for in
      const moreBox = box.querySelector("#scPhMore");
      const photosHtml = () => {
        const more = ph.more || [];
        if (!ph.src) { moreBox.innerHTML = ""; return; }
        if (ph.hairFrom && !more.some(m => m.key === ph.hairFrom && m.L)) ph.hairFrom = "";
        moreBox.innerHTML = `<div class="sc-phmore"><p class="sc-phmore-h">Other angles</p>`
          + more.map(m => `<div class="sc-phmcard"><canvas data-ph-thumb="${m.key}" width="64" height="64" aria-hidden="true"></canvas><div>`
            + `<label class="sc-field"><span>${esc(m.name || "Photo")}</span><select data-ph-kind="${m.key}" title="Which way the face is turned">${ANGLE_KINDS.map(([k, t]) => `<option value="${k}"${k === m.kind ? " selected" : ""}${k !== "back" && !m.L ? " disabled" : ""}>${t}</option>`).join("")}</select></label>`
            + (m.L ? "" : `<small class="hint">No face found, so it's kept but not used.</small>`)
            + (m.q?.why?.length ? `<small class="hint">${m.q.why.join(", ").replace(/^./, c => c.toUpperCase())}: ${(PH.moreQ ?? PHOTO_MORE_Q) ? "counts for less" : "may help less"}.</small>` : "")
            + `</div><button type="button" class="x" data-ph-mrm="${m.key}" aria-label="Remove this photo" title="Remove this photo">×</button></div>`).join("")
          + (more.length < 5 ? `<button type="button" class="btn small" id="scPhMoreAdd" title="Side and angled photos help with the nose, chin and brow">Add photos from other angles…</button>` : "")
          + `<input type="file" id="scPhMoreIn" accept="image/png, image/jpeg, image/webp, .jpg, .jpeg, .png, .webp" multiple hidden>`
          + (more.some(m => m.L) ? field("Hair and clothes from", `<select id="scPhHairFrom"><option value="">The first photo</option>${more.filter(m => m.L).map(m => `<option value="${m.key}"${m.key === ph.hairFrom ? " selected" : ""}>${esc(m.name || "Photo")}</option>`).join("")}</select>`) : "")
          + (more.some(m => m.kind === "side" || m.kind === "angled") ? ""   // (13 Dec 2026: turned photos helped on real faces; another face-on one didn't, STAGE_LEDGER)
            : more.length ? `<p class="hint">A photo from the side or at an angle would help more than another face-on one.</p>`
            : `<p class="hint"><strong>Add a photo from the side</strong> if you have one: a face-on photo shows little of the nose, chin and brow. Different light or clothes are fine.</p>`)
          + `</div>`;
        for (const m of more) {
          const c = moreBox.querySelector(`[data-ph-thumb="${m.key}"]`), g = c?.getContext("2d");
          if (!g) continue;
          const k = Math.max(64 / m.src.width, 64 / m.src.height);
          g.drawImage(m.src, (64 - m.src.width * k) / 2, (64 - m.src.height * k) / 2, m.src.width * k, m.src.height * k);
        }
      };
      moreBox.addEventListener("click", e => {
        if (e.target.closest("#scPhMoreAdd")) return moreBox.querySelector("#scPhMoreIn")?.click();
        const rm = e.target.closest("[data-ph-mrm]")?.dataset.phMrm;
        if (rm) { ph.more = (ph.more || []).filter(m => m.key !== rm); photosHtml(); refit(); }
      });
      moreBox.addEventListener("change", e => {
        if (e.target.id === "scPhMoreIn") { const f = [...(e.target.files || [])]; e.target.value = ""; if (f.length) addMore(f); return; }
        if (e.target.id === "scPhHairFrom") { ph.hairFrom = e.target.value; ph.styles = null; ph.outfits = null; if (ph.spec) settings(); return; }
        const k = e.target.dataset.phKind, m = k && (ph.more || []).find(x => x.key === k);
        if (m) { m.kind = e.target.value; refit(); }
      });
      // (13 Dec 2026) more photos of the same person, from other angles: each one's face found and its angle read
      // (face on, angled or side; no face: the back of the head), then the face made again from all of them
      const ANGLE_KINDS = [["front", "Face on"], ["angled", "Angled"], ["side", "Side"], ["back", "Back"]];
      const kindOf = yaw => Math.abs(yaw) < 0.26 ? "front" : Math.abs(yaw) < 0.87 ? "angled" : "side";   // (15 and 50 degrees)
      // (13 Dec 2026) how good another photo is for the face: its face's brightness (mean luma of the face's points,
      // 0-255), sharpness (the face crop's edge strength against its size), size (eye span in pixels) and expression
      // (the largest smile or open mouth from its blend shapes). Shown on its card; PH.moreQ weighs it in the fit.
      const PHOTO_MORE_Q = false;   // (13 Dec 2026: weak extra photos counting for less; not measured, so they only get the note)
      const PHOTO_DIM = 70, PHOTO_BLUR = 6, PHOTO_SMALL = 40, PHOTO_SMILE = 0.45;
      const photoQuality = async m => {
        if (!m.L) return null;
        const W = m.src.width, H = m.src.height, g = m.src.getContext("2d"), px = g.getImageData(0, 0, W, H).data;
        const at = (x, y) => { const o = 4 * (Math.min(H - 1, Math.max(0, y | 0)) * W + Math.min(W - 1, Math.max(0, x | 0))); return 0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2]; };
        const pts = m.L.slice(0, 468), light = pts.reduce((t, q) => t + at(q.x * W, q.y * H), 0) / pts.length;
        const span = Math.hypot((m.L[263].x - m.L[33].x) * W, (m.L[263].y - m.L[33].y) * H);
        const xs = pts.map(q => q.x * W), ys = pts.map(q => q.y * H), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
        const step = Math.max(1, (x1 - x0) / 96);   // (the face at about 96 across, so a big photo isn't counted sharper)
        let e = 0, k = 0;
        for (let y = y0 + step; y < y1 - step; y += step) for (let x = x0 + step; x < x1 - step; x += step) {
          e += Math.abs(4 * at(x, y) - at(x - step, y) - at(x + step, y) - at(x, y - step) - at(x, y + step)); k++;
        }
        const sharp = k ? e / k : 0, bs = await photoShapes(m).catch(() => null);
        const smile = bs ? Math.max(bs.mouthSmileLeft || 0, bs.mouthSmileRight || 0, bs.jawOpen || 0) : 0;
        const why = [light < PHOTO_DIM && "dim", sharp < PHOTO_BLUR && "blurred", span < PHOTO_SMALL && "the face is small", smile > PHOTO_SMILE && "smiling or talking"].filter(Boolean);
        return {light: +light.toFixed(1), sharp: +sharp.toFixed(2), span: +span.toFixed(1), smile: +smile.toFixed(3), why};
      };
      const addMore = async files => {
        const room = 5 - (ph.more || []).length;
        if (room <= 0) return toast("Five more photos at most: remove one first.", true);
        let added = 0;
        for (const f of [...files].slice(0, room)) {
          if (f.size > 25e6 || /\.(heic|heif)$/i.test(f.name) || /hei[cf]/i.test(f.type)) { toast(`Couldn't use ${f.name}: try a JPEG or PNG under 25 MB.`, true); continue; }
          let bmp;
          try { bmp = await createImageBitmap(f, {imageOrientation: "from-image"}); } catch { toast(`Couldn't open ${f.name}. Try a JPEG or PNG.`, true); continue; }
          const k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), src = document.createElement("canvas");
          src.width = Math.round(bmp.width * k); src.height = Math.round(bmp.height * k);
          src.getContext("2d").drawImage(bmp, 0, 0, src.width, src.height); bmp.close?.();
          let L = null;
          try { L = (await findFaces(src))[0]?.L || null; } catch (e) { console.warn("photo Sim: another photo's face couldn't be looked for", e); }
          const yaw = L ? faceYaw(L) : 0;
          const m = {key: `m${++ph.moreN}`, src, name: f.name.replace(/\.[^.]+$/, "").slice(0, 60), L, yaw, kind: L ? kindOf(yaw) : "back", blob: f};
          m.q = await photoQuality(m).catch(() => null);
          (ph.more ||= []).push(m);
          added++;
        }
        if (!added) return;
        photosHtml();
        if (ph.cv) run(); else if (ph.spec && ph.id) refit();
      };
      const refit = async () => { if (ph.cv) return run(); };
      // the photo the hairstyle and clothes are looked for in: the first, or the one chosen under Hair and clothes from
      // (its own face; what the pickers keep, such as the hair's outline, kept on ph as before)
      const hairPh = () => {
        const m = ph.hairFrom && (ph.more || []).find(x => x.key === ph.hairFrom && x.L);
        if (!m) return ph;
        return new Proxy(ph, {get: (o, k) => k === "src" ? m.src : k === "L" ? m.L : k === "faces" ? [{L: m.L}] : k === "pick" ? 0 : o[k], set: (o, k, v) => { o[k] = v; return true; }});
      };
      box.querySelector("#scPhSex")?.addEventListener("change", e => { ph.sexTouched = true; e.target.title = ""; run(); });
      if (!MAKEUP) makeupTable().then(() => { if (MAKEUP && ph.spec && box.isConnected) settings(); });
      if (!ACC) accTable().then(() => { if (ACC && ph.spec && box.isConnected) settings(); });   // (0.70c: the glasses and jewellery menus)   // (0.70: the make-up menus, once their list is in)
      box.querySelector("#scPhAge")?.addEventListener("change", e => { ph.age = PHOTO_AGES.includes(e.target.value) ? e.target.value : "Adult"; run(); });
      // (the photo with each face found boxed and numbered; a click on another face uses that one)
      const drawFaces = () => {
        const cv = ph.cv, g = cv?.getContext("2d");
        if (!g || !ph.src) return;
        g.drawImage(ph.src, 0, 0);
        if (!ph.faces || ph.faces.length < 2) return;
        ph.faces.forEach((fc, k) => {
          const [x0, y0, x1, y1] = fc.box.map((c, j) => c * (j % 2 ? cv.height : cv.width));
          g.lineWidth = Math.max(2, cv.width / 300); g.strokeStyle = k === ph.pick ? "#4fc3f7" : "rgba(255,255,255,0.8)";
          g.strokeRect(x0, y0, x1 - x0, y1 - y0);
          g.font = `bold ${Math.max(14, cv.width / 40)}px system-ui, sans-serif`; g.fillStyle = g.strokeStyle; g.fillText(String(k + 1), x0 + 4, y0 - 6);
        });
      };
      box.querySelector("#scPhPhoto")?.addEventListener("click", e => {
        const cv = ph.cv, r = cv.getBoundingClientRect(), sc = Math.min(r.width / cv.width, r.height / cv.height);
        const x = (e.clientX - r.left - (r.width - cv.width * sc) / 2) / (cv.width * sc), y = (e.clientY - r.top - (r.height - cv.height * sc) / 2) / (cv.height * sc);
        if (ph.refPick && ph.src && x >= 0 && y >= 0 && x <= 1 && y <= 1) {   // (Phase 4b, item 21: the white or grey they clicked, a small patch's mean)
          const R = Math.max(2, Math.round(ph.src.width / 200)), px = ph.src.getContext("2d").getImageData(Math.max(0, Math.round(x * ph.src.width) - R), Math.max(0, Math.round(y * ph.src.height) - R), 2 * R + 1, 2 * R + 1).data, m = [0, 0, 0];
          for (let i = 0; i < px.length; i += 4) for (let c = 0; c < 3; c++) m[c] += px[i + c] / 255 / (px.length / 4);
          ph.refPick = false;
          if (Math.max(...m) < 0.08) { settings(); return toast("Couldn't use that spot: it's too dark. Click something lighter.", true); }
          ph.ref = m; recolour();
          return;
        }
        if (!ph.faces || ph.faces.length < 2) return;
        const k = ph.faces.findIndex(fc => x >= fc.box[0] && x <= fc.box[2] && y >= fc.box[1] && y <= fc.box[3]);
        if (k < 0 || k === ph.pick) return;
        ph.pick = k; ph.spec = ph.spec ? {...ph.spec, name: ph.spec.name} : null; run();
      });
      // (Phase 4b) the colours read again, as a white point is clicked or forgotten: skin, eyes and hair only
      const recolour = async () => {
        const sp = ph.spec;
        if (!sp || !ph.L) return settings();
        try {
          const custom = await customLoad(sp.sex, ph.age || "Adult"), col = await photoColours(ph.src, ph.L, custom, {ref: ph.ref, sex: sp.sex, age: ph.age});
          if (ph.spec !== sp) return;
          ph.codes = col.codes; ph.look = {...col.look, ...(ph.look?.hair ? {hair: ph.look.hair} : {})}; ph.hairGap = col.raw.hairGap; ph.leadSrc = ph.src; ph.leadL = ph.L; ph.leadName = "";
          for (const k of ["skin", "eyeg", "hairg"]) delete sp[k];
          Object.assign(sp, {tone: col.tone, eye: col.eye, hair: col.hair}, col.custom);
          settings(); show();
        } catch (er) { console.warn("photo colours:", er); toast(`Couldn't read the colours again: ${why(er, "the photo couldn't be read")}. Try again.`, true); }
      };
      // (Phase 4b, item 22) the photo the colours are read from: the best lit of those showing the face (see colourLead)
      const colourLead = () => {
        if (ph.ref || !(PH.colourLead ?? PHOTO_COLOUR_LEAD)) return {src: ph.src, L: ph.L};
        const all = [{src: ph.src, L: ph.L, q: ph.q}, ...(ph.more || []).filter(m => m.L && m.kind !== "back")];
        return all.reduce((b, m) => leadScore(m.q) > leadScore(b.q) + LEAD_MARGIN ? m : b);
      };
      set.addEventListener("click", e => {   // (Phase 4b: the white point)
        if (e.target.closest("#scPhRef")) { ph.refPick = true; settings(); return; }
        if (e.target.closest("#scPhRefNo")) { ph.refPick = false; settings(); return; }
        if (e.target.closest("#scPhRefOff")) { ph.ref = null; recolour(); }
      });
      set.addEventListener("click", e => {   // (13 Dec 2026: the settings' tabs)
        const t = e.target.closest("[data-ph-tab]")?.dataset.phTab;
        if (t && t !== ph.tab) { ph.tab = t; settings(); set.querySelector(`#scPhTab-${t}`)?.focus(); }
      });
      set.addEventListener("keydown", e => {
        const t = e.target.closest?.("[data-ph-tab]");
        if (!t || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
        const all = [...set.querySelectorAll("[data-ph-tab]")], i = all.indexOf(t), nx = all[(i + (e.key === "ArrowRight" ? 1 : all.length - 1)) % all.length];
        e.preventDefault(); nx?.click();
      });
      set.addEventListener("input", e => {
        const t = e.target;
        if (t.dataset.phSlider) { ph.spec.fit = {...ph.spec.fit, [t.dataset.phSlider]: +t.value / 100}; later(); }   // (a new object: a likeness search running meanwhile sees it changed)
      });
      set.addEventListener("change", async e => {
        const t = e.target, sp = ph.spec;
        if (t.id === "scPhGameAge" && ph.game) { ph.game.age = PHOTO_AGES.includes(t.value) ? t.value : "Adult"; return settings(); }   // (0.73b: the steps name the age)
        if (t.id === "scPhName") sp.name = t.value.trim().slice(0, 60) || "A photo Sim";
        const cuNow = customNow(sp.sex, ph.age || "Adult"), cid = t.value?.startsWith?.("c:") ? t.value.slice(2) : "";
        const setCmk = (k, v, also = []) => { const m = {...(sp.cmk || {})}; for (const x of [k, ...also]) delete m[x]; if (v) m[k] = v; if (Object.keys(m).length) sp.cmk = m; else delete sp.cmk; };
        if (t.id === "scPhTone") { if (cid) { sp.skin = cid; sp.tone = cuNow?.skin?.find(x => x.id === cid)?.tone || sp.tone; } else { delete sp.skin; sp.tone = +t.value; } show(); }
        if (t.id === "scPhEye") { if (cid) { sp.eyeg = cid; sp.eye = cuNow?.eye?.find(x => x.id === cid)?.eye || sp.eye; } else { delete sp.eyeg; sp.eye = t.value; } show(); }
        if (t.id === "scPhHair") {
          if (cid) { sp.hairg = cid; sp.hair = cuNow?.hair?.find(x => x.id === cid)?.hair || sp.hair; } else { delete sp.hairg; sp.hair = t.value; }   // (a custom colour: its hairstyles' nearest game colour for the style below)
          const at = (ph.styles || []).findIndex(x => x[0] === sp.style || x[4]?.some(c => c[0] === sp.style));   // (0.48: the style in that colour, if it comes in it)
          if (at >= 0) { const x = ph.styles[at], [k, nm, f] = hairIn(x[4], sp.hair); ph.styles[at] = [k, nm, f, x[3], x[4]]; sp.style = k; sp.sname = nm.slice(0, 120); settings(); }
          else if (sp.style) {   // (B: a photo Sim being changed has no list of styles; their own style is looked up in the new colour)
            const want = sp.hair, style = sp.style;
            try {
              const got = await api(`/api/studio/photo/haircolours.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(ph.age || "Adult")}&sex=${sp.sex}&key=${encodeURIComponent(style)}`);
              if (got?.error) throw new Error(got.error);
              const [k, nm] = got.items?.length ? hairIn(got.items, want) : [];
              if (k && ph.spec === sp && sp.hair === want && sp.style === style) { sp.style = k; sp.sname = nm.slice(0, 120); settings(); }
            } catch (er) { prog.textContent = `Couldn't find their hairstyle in that colour: ${why(er, "the tracker didn't answer")}. Choose the hairstyle again.`; }
          }
          show();
        }
        if (t.id === "scPhBrow") { if (cid) setCmk("brows", cid); else { setCmk("brows", ""); sp.brow = t.value; } show(); }
        if (t.id === "scPhBeard") {
          if (cid) setCmk(cuNow?.makeup?.stubble?.some(x => x.id === cid) ? "stubble" : "beard", cid, ["beard", "stubble"]);
          else { setCmk("beard", "", ["stubble"]); sp.beard = t.value; }
          show();
        }
        if (t.id === "scPhSims") {   // (0.71: the face made again from what's distinct about them, at the Sims-style strength or not)
          const was = ph.sims;
          ph.sims = t.checked;
          try {
            // (0.74: the kept distinct face only while the face is still as it was carried across; moved sliders or a
            // closer likeness are worked back from the face as it is now, so they aren't lost)
            const base = ph.distinctFit && sp.fit === ph.carriedFit ? ph.distinctFit : await uncarry(sp.fit, sp.sex, was ? SIMS_STYLE : null);
            sp.fit = await carryAcross(base, sp.sex, ph.sims ? SIMS_STYLE : null);
            ph.distinctFit = base; ph.carriedFit = sp.fit;
          } catch (err) { ph.sims = was; t.checked = was; prog.textContent = `Couldn't change the face: ${why(err, "the Studio's tables didn't load")}. Try again.`; }
          settings(); show();
        }
        if (t.id === "scPhAcc") { ph.accOn = t.checked; if (t.checked) sp.acc = ph.glasses ? {glasses: (PH.glassesLook || GLASSES_LOOK)[ph.glasses]} : {}; else delete sp.acc; settings(); show(); }
        if (t.id.startsWith("scPhAcc-")) { const k = t.id.slice(8), m = {...(sp.acc || {})}; if (t.value) m[k] = t.value; else delete m[k]; sp.acc = m; show(); }
        if (t.id.startsWith("scPhMk-")) { const k = t.id.slice(7), m = {...(sp.makeup || {})}; delete m[k]; if (t.value && !cid) m[k] = t.value; sp.makeup = m; setCmk(k, cid); show(); }
        if (t.id.startsWith("scPhMark-")) { const m = sp.marks?.[+t.id.slice(9)]; if (m) { if (t.checked) delete m.off; else m.off = true; show(); } }
        if (t.id === "scPhBody") { if (t.value === "fit" || t.value === "fat") sp.body = t.value; else delete sp.body; }
        if (t.id === "scPhOutfit") { const x = (ph.outfits || []).find(s => s[0] === t.value); sp.outfit = t.value; sp.oname = t.value ? (x ? x[1].slice(0, 120) : sp.oname || "") : ""; }
        if (t.id === "scPhStyle") {
          const x = [...(ph.styles || [])].find(s => s[0] === t.value); sp.style = t.value; sp.sname = t.value ? (x ? x[1].slice(0, 120) : sp.sname || "") : "";
          await hairShape(ph, sp.style).catch(er => console.warn("hair shape:", er));   // (0.67, D3: made to the photo too, or none)
          show();
        }
        if (t.id === "scPhStrength") { ph.strength = +t.value / 100; const n = ++ph.run; prog.textContent = "Fitting the game's face sliders…"; try { await fitNow(n); if (n !== ph.run) return; prog.textContent = "Done."; settings(); show(); } catch (er) { if (n === ph.run) prog.textContent = `Couldn't fit the face: ${why(er)}. Try again.`; } }
      });
      set.addEventListener("click", async e => {
        const g = e.target.closest("[data-ph-grp]");
        if (g) { store.set("scPhGroup", g.dataset.phGrp); settings(); return; }
        if (e.target.closest("#scPhMarksFind") && ph.L && !ph.finding) {   // (Phase 2, 2.5)
          ph.finding = true; settings();
          const src = ph.src, still = () => ph.src === src && box.isConnected;
          try {
            prog.textContent = "Looking for skin marks in the photo…";
            const mk = await photoMarks(ph);
            if (!still()) return;
            ph.marksLooked = true;
            if (mk.length) ph.spec.marks = mk; else delete ph.spec.marks;
            prog.textContent = mk.length ? `Found ${mk.length === 1 ? "one skin mark" : mk.length + " skin marks"}; untick any to leave it off.` : "No skin marks found in the photo.";
            show();
          } catch (er) { if (still()) prog.textContent = `Couldn't look for skin marks: ${why(er, "the photo model didn't start")}. Try again.`; console.warn("skin marks:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhCheck") && !ph.finding) {   // (Phase 2, 2.3)
          ph.finding = true; ph.check = null; settings();
          const src = ph.src, still = () => ph.src === src && box.isConnected;
          try {
            ph.check = await closerMatches(ph, txt => { if (still()) prog.textContent = txt; });
            if (!still()) return;
            prog.textContent = ph.check.length ? "Closer matches found: tick the ones to use. Nothing changes until you press Use the ticked ones."
              : ph.L ? "Nothing closer: what they have is still the nearest of everything there is now."
              : ph.spec.codes ? "Nothing closer for their colours. Their photo wasn't kept, so the hairstyle and clothes can't be checked."
              : "Their photo wasn't kept and no colours from it were stored, so there's nothing to compare.";
          } catch (er) { if (still()) prog.textContent = `Couldn't check for closer matches: ${why(er, "the photo model didn't start")}. Try again.`; console.warn("closer matches:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhCheckUse") && ph.check?.length) {
          const before = JSON.parse(JSON.stringify(ph.spec)), sp = ph.spec;
          let n = 0;
          ph.check.forEach((c, i) => { if (box.querySelector(`#scPhCheck-${i}`)?.checked) { c.apply(sp); n++; } });
          if (!n) { prog.textContent = "Nothing was ticked, so nothing changed."; return; }
          ph.checkUndo = before; ph.check = null;
          prog.textContent = "Changed here. Press Save to keep them, or Put back to undo.";
          settings(); show();
          return;
        }
        if (e.target.closest("#scPhCheckBack") && ph.checkUndo) {
          ph.spec = ph.checkUndo; ph.checkUndo = null; ph.check = null;
          prog.textContent = "Put back as they were.";
          settings(); show();
          return;
        }
        if (e.target.closest("#scPhCheckNo")) { ph.check = null; prog.textContent = "Kept as they are."; settings(); return; }
        if (e.target.closest("#scPhOutfitFind") && ph.L && !ph.finding) {   // (0.50)
          ph.finding = true; settings();
          const src = ph.src, L = ph.L, still = () => ph.src === src && ph.L === L && box.isConnected;
          try {
            prog.textContent = "Finding their clothes in the photo…";
            const got = await closestOutfits(hairPh(), pct => { if (still()) prog.textContent = `Comparing the outfits (the first time takes half a minute): ${pct}%`; });
            if (!still()) return;
            ph.outfits = got.slice(0, 5);
            if (ph.outfits.length) { ph.spec.outfit = ph.outfits[0][0]; ph.spec.oname = ph.outfits[0][1].slice(0, 120); }
            prog.textContent = ph.outfits.length ? "The closest is chosen; you'll see it on them in the scene. The others are under Clothes." : "Couldn't find an outfit to compare: none could be read. Try again.";
          } catch (er) { if (still()) prog.textContent = `Couldn't find the closest outfits: ${why(er, "the photo model didn't start")}. Try again.`; console.warn("outfits:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhCloser") && ph.L && !ph.finding) {   // (0.62)
          ph.finding = true; settings();
          const n = ph.run, src = ph.src, still = () => n === ph.run && ph.src === src && box.isConnected;
          try {
            prog.textContent = "Starting the face recogniser…";
            const was = ph.spec.fit;
            const fit = await closer(n, LIKENESS_TRIES, {...was}, (k, all) => { if (still()) prog.textContent = `Trying slider changes: ${Math.round(100 * k / all)}%`; });
            if (!still()) return;
            if (!ph.likeness) prog.textContent = "Couldn't look for a closer likeness: the Sim's drawing couldn't be compared with the photo. Try again.";
            else if (ph.spec.fit !== was) prog.textContent = "Stopped: a slider was moved meanwhile, so that change is kept. Try again to look further.";
            else if (ph.likeness[1] > ph.likeness[0]) { ph.spec.fit = fit; show(); prog.textContent = "Found a closer likeness. Undo it by moving How closely to follow the photo."; }
            else prog.textContent = "Couldn't find a closer likeness: none of the changes looked more like the photo.";
          } catch (er) { if (still()) prog.textContent = `Couldn't look for a closer likeness: ${why(er, "the face recogniser didn't start")}. Try again.`; console.warn("likeness:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhStyleFind") && ph.L && !ph.finding) {   // (0.48)
          ph.finding = true; settings();
          const src = ph.src, L = ph.L, still = () => ph.src === src && ph.L === L && box.isConnected;   // (the photo and face as they were: a slider moved meanwhile doesn't matter)
          try {
            ph.hairAge = ph.age || "Adult";
            const map = await headMap(ph.spec.sex, ph.hairAge);
            prog.textContent = "Finding the hair in the photo…";
            const got = await closestHair(hairPh(), map, pct => { if (still()) prog.textContent = `Comparing the hairstyles: ${pct}%`; });
            if (!still()) return;
            ph.styles = got.slice(0, 5);
            if (ph.styles.length) {
              ph.spec.style = ph.styles[0][0]; ph.spec.sname = ph.styles[0][1].slice(0, 120);
              await hairShape(ph, ph.spec.style).catch(er => console.warn("hair shape:", er));
              if (!still()) return;
              show();
            }
            prog.textContent = ph.styles.length ? "The closest is on them; the others are under Hairstyle." : "Couldn't find a hairstyle to compare: none could be read. Try again.";
          } catch (er) { if (still()) prog.textContent = `Couldn't find the closest hairstyles: ${why(er, "the photo model didn't start")}. Try again.`; console.warn("hairstyles:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (ph.game && await photoGameClick(ph, e, () => { if (box.isConnected) settings(); })) return;
        if (e.target.closest("#scPhShare")) return window.Studio?.share("photo", [ph.id]);   // (phase 4.3)
        if (e.target.closest("#scPhDel")) {
          let got;
          try { got = await api("/api/studio/photosim/delete", {id: ph.id}); } catch (er) { return toast(`Couldn't remove them: ${why(er)}. Try again.`, true); }
          PH.sims = null; closeDialog();
          toast("Removed from My photo Sims", false, 0, {action: {label: "Undo", run: async () => {
            try { await api("/api/studio/photosim", {sim: got.was, id: got.was.id}); PH.sims = null; S.actors.forEach(a => { if (a.rec.photo === got.was.id) { a.loaded = ""; a.err = ""; } }); kidsOfPhoto(got.was.id); await refresh(); render(); sideAndTop(); }
            catch (er) { toast(`Couldn't put them back: ${why(er)}. Try again.`, true); }
          }}});
          for (const k of [...stageCache.keys()]) if (k.startsWith("photo|")) stageCache.delete(k);
          S.actors.forEach(a => { if (a.rec.photo === ph.id) { a.loaded = ""; a.stage = null; a.sk = null; } });
          kidsOfPhoto(ph.id);
          await refresh(); render(); return sideAndTop();
        }
        if (e.target.closest("#scPhSave")) {
          const sp = ph.spec;
          sp.name = (box.querySelector("#scPhName")?.value || sp.name).trim().slice(0, 60) || "A photo Sim";
          const keep = !!box.querySelector("#scPhKeep")?.checked;
          if (!keep) sp.photo = "";
          else if (ph.src && !(ph.kept && ph.kept === ph.src)) {   // (0.49: a photo not sent yet)
            try {
              const blob = await new Promise(ok => ph.src.toBlob(ok, "image/jpeg", 0.9));
              if (!blob) throw new Error("this window couldn't make the picture");
              const data = await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the photo couldn't be read")); rd.readAsDataURL(blob); });
              sp.photo = (await api("/api/studio/picture", {data})).id || "";
              ph.kept = ph.src;
            } catch (er) { return toast(`Couldn't keep the photo: ${why(er)}. Try again, or untick Keep the photo.`, true); }
          }
          if (!keep) delete sp.photos;
          else {   // (13 Dec 2026) the other photos too, each sent once
            try {
              const out = [];
              for (const m of ph.more || []) {
                if (!m.pic) {
                  const blob = await new Promise(ok => m.src.toBlob(ok, "image/jpeg", 0.9));
                  if (!blob) throw new Error("this window couldn't make the picture");
                  const data = await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the photo couldn't be read")); rd.readAsDataURL(blob); });
                  m.pic = (await api("/api/studio/picture", {data})).id || "";
                }
                if (m.pic) out.push({photo: m.pic, kind: m.kind, yaw: +m.yaw.toFixed(3)});
              }
              if (out.length) sp.photos = out; else delete sp.photos;
            } catch (er) { return toast(`Couldn't keep the other photos: ${why(er)}. Try again, or untick Keep the photos.`, true); }
          }
          let got;
          try { got = await api("/api/studio/photosim", {sim: {name: sp.name, sex: sp.sex, fit: sp.fit, tone: sp.tone, eye: sp.eye, brow: sp.brow, hair: sp.hair, beard: sp.beard || "", style: sp.style || "", sname: sp.sname || "", outfit: sp.outfit || "", oname: sp.oname || "", photo: sp.photo || "", pick: Math.max(0, Math.min(9, ph.pick || 0)), strength: ph.strength, v: sp.v === 2 ? 2 : 1, ...(ph.age !== "Adult" ? {age: ph.age} : {}),
            ...(sp.hshape && sp.style ? {hshape: sp.hshape} : {}), ...(Object.keys(sp.makeup || {}).length ? {makeup: sp.makeup} : {}),   // (0.70: make-up kept too)
            ...(ph.accOn && Object.keys(sp.acc || {}).length ? {acc: sp.acc} : {}), ...(ph.sims && photoFitAge(ph) === "Adult" ? {sims: true} : {}), ...(sp.body && photoFitAge(ph) !== "Child" ? {body: sp.body} : {}),
            ...photoCustomOf(sp), ...photoCodesOf(ph, sp), ...photoLookOf(ph, sp), ...(sp.marks?.length ? {marks: sp.marks} : {}), ...(sp.photos?.length ? {photos: sp.photos} : {})}, id: ph.id}); }   // (Phase 2: custom skin, colours and make-up; the photo's colours)   // (0.70c: glasses and jewellery, when ticked; 0.72: the body shape)
          catch (er) { return toast(`Couldn't save them: ${why(er)}. Try again.`, true); }
          await photoSims(true);
          if (ph.id) {   // (changed: everyone in the scene who is them drawn again; the box stays, for In the game)
            S.actors.forEach(a => { if (a.rec.photo === ph.id) { a.loaded = ""; a.stage = null; } });
            for (const k of [...stageCache.keys()]) if (k.startsWith("photo|")) stageCache.delete(k);
            kidsOfPhoto(ph.id);
            toast("Saved");
            if (box.isConnected) settings();
            return refresh().then(() => { render(); sideAndTop(); });
          }
          // (Part 7) saved and added: the box stays open on its next step, Put in the game
          const added = await addPhoto(got.id);
          if (!box.isConnected) return;
          ph.id = got.id; ph.game = null;
          prog.textContent = added ? "Saved and added to the scene; Put in the game is below." : "Saved, but not added to the scene; Put in the game is below.";
          settings();
          requestAnimationFrame(() => box.querySelector(".sc-phgame")?.scrollIntoView({block: "nearest", behavior: "smooth"}));
        }
      });
      (async () => {   // (the sliders' names, from the game's own face basis, once)
        if (!S.photoSliders) { const got = await api(`/api/studio/photo/sliders.json`).catch(() => null); if (Object.keys(got?.sliders || {}).length) S.photoSliders = got.sliders; }
        if (edit) { try { await headMap(edit.sex, ph.age); } catch {} settings(); show(); }
        if (edit?.photo) {   // (0.49)
          let src = null;
          try {
            const r = await fetch(`/api/studio/picture?id=${edit.photo}`);
            if (!r.ok) throw new Error("gone");
            const bmp = await createImageBitmap(await r.blob()), cv = box.querySelector("#scPhPhoto");
            src = document.createElement("canvas");
            src.width = cv.width = bmp.width; src.height = cv.height = bmp.height;
            src.getContext("2d").drawImage(bmp, 0, 0); bmp.close?.();
            if (!box.isConnected) return;
            ph.src = src; ph.cv = cv; ph.kept = src; cv.hidden = false; cv.parentElement.hidden = false;
          } catch {   // (it's gone: not kept again unless another photo is chosen)
            if (box.isConnected) { prog.textContent = "Their kept photo isn't there any more."; ph.spec.photo = ""; box.querySelector("#scPhKeep").checked = false; box.querySelector("#scPhKeepRow").hidden = true; }
            return;
          }
          try {
            prog.textContent = "Finding the face in the photo…";
            const faces = await findFaces(src);
            if (!box.isConnected || ph.src !== src) return;
            ph.faces = faces; ph.pick = Math.min(edit.pick || 0, Math.max(0, faces.length - 1));
            ph.L = faces[ph.pick]?.L || null;
            if (ph.L) { try { const c = await photoColours(src, ph.L); ph.codes = c.codes; ph.look = {...c.look, ...(edit.look?.hair ? {hair: edit.look.hair} : {})}; } catch {} }   // (0.77: the photo's colours, for a recolour in them)
            if (!box.isConnected || ph.src !== src) return;
            for (const k of edit.photos || []) {   // (13 Dec 2026: their other kept photos)
              try {
                const r2 = await fetch(`/api/studio/picture?id=${k.photo}`);
                if (!r2.ok) continue;
                const bm = await createImageBitmap(await r2.blob()), c2 = document.createElement("canvas");
                c2.width = bm.width; c2.height = bm.height; c2.getContext("2d").drawImage(bm, 0, 0); bm.close?.();
                const L2 = k.kind === "back" ? null : (await findFaces(c2))[0]?.L || null;
                const m2 = {key: `m${++ph.moreN}`, src: c2, name: `${ANGLE_KINDS.find(a => a[0] === k.kind)?.[1] || "Other"} photo`, L: L2, yaw: L2 ? faceYaw(L2) : 0, kind: L2 || k.kind === "back" ? k.kind : "back", pic: k.photo};
                m2.q = await photoQuality(m2).catch(() => null);
                ph.more.push(m2);
              } catch {}
              if (!box.isConnected || ph.src !== src) return;
            }
            drawFaces(); photosHtml(); settings();
            prog.textContent = ph.L ? "Their photos, as kept. Change anything in the settings." : "Their photo, as kept; the face model couldn't find the face in it again.";
          } catch (er) { if (box.isConnected && ph.src === src) { drawFaces(); prog.textContent = `Their photo, as kept. Couldn't find the face in it: ${why(er, "the face model didn't start")}. Try again later.`; } }
        }
      })();
    });
  }

  // ---------------------------------------------------------------- the camera copied from a video (0.20)
  // Ours, measured two ways. (a) The framing of the person the Sim copies: how big they are in the picture gives the
  // zoom, where they are gives the pan and height (in their own body heights, so it holds whatever the zoom). (b) How
  // the background moves (a small grey copy of each frame, the person left out, matched shift by shift): a sudden
  // jump is a cut, where the smoothing starts again; a background sliding while they turn suggests the camera went
  // round them. Every channel smoothed with a One Euro filter (Casiez et al.), which keeps quick moves and calms jitter.
  const SIM_HEIGHT = 1.7;
  function oneEuro(fps, mincut = 1, beta = 0.3, dcut = 1) {
    let x = null, dx = 0;
    const alpha = c => { const te = 1 / fps, tau = 1 / (2 * Math.PI * c); return 1 / (1 + tau / te); };
    return {reset() { x = null; dx = 0; }, f(v) {
      if (x === null) { x = v; return v; }
      const d = (v - x) * fps, ad = alpha(dcut);
      dx = ad * d + (1 - ad) * dx;
      const a = alpha(mincut + beta * Math.abs(dx));
      return (x = a * v + (1 - a) * x);
    }};
  }
  // the background's shift from one small grey frame to the next (pixels), and how different they still are after it;
  // the person's box (a little bigger) left out
  function bgShift(a, b, w, h, box) {
    const R = 6, step = 3;
    const out = (x, y) => box && x >= (box[0] - 0.05) * w && x <= (box[2] + 0.05) * w && y >= (box[1] - 0.05) * h && y <= (box[3] + 0.05) * h;
    const sadAt = (dx, dy) => {
      let sum = 0, n = 0;
      for (let y = R; y < h - R; y += step) for (let x = R; x < w - R; x += step) {
        if (out(x, y)) continue;
        sum += Math.abs(a[y * w + x] - b[(y + dy) * w + x + dx]); n++;
      }
      return n < 60 ? NaN : sum / n;   // (too little background to tell: the person fills the frame)
    };
    // (every second shift first, then the eight round the best: about a third of the work of trying them all)
    let best = {dx: 0, dy: 0, sad: Infinity};
    const tryAt = (dx, dy) => { const v = sadAt(dx, dy); if (v < best.sad) best = {dx, dy, sad: v}; return v; };
    if (isNaN(tryAt(0, 0))) return {dx: 0, dy: 0, sad: NaN};
    for (let dy = -R; dy <= R; dy += 2) for (let dx = -R; dx <= R; dx += 2) if (dx || dy) tryAt(dx, dy);
    const c = best;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const x = c.dx + dx, y = c.dy + dy;
      if ((dx || dy) && Math.abs(x) <= R && Math.abs(y) <= R) tryAt(x, y);
    }
    return best;
  }
  // [{dx, dy, sad, cut}] for every frame (the first: no move), from bodyPoints' small grey frames
  // (0.31) whether the camera stood still behind someone (its background moved less than a twentieth of the picture
  // in all, cuts aside): only then is their place in the picture where they are on the floor. A photo stands still.
  function stillCamera(frames, track) {
    if (frames.length <= 2) return true;
    const bg = backgroundMoves(frames, track.f), w = frames.gw || 1, h = frames.gh || 1;
    let x = 0, y = 0, x0 = 0, x1 = 0, y0 = 0, y1 = 0, moved = 0;
    bg.forEach(b => {
      if (b.cut || !isFinite(b.dx)) { x = y = 0; return; }   // (each shot from where it starts)
      x += b.dx; y += b.dy; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      if (Math.abs(b.dx) + Math.abs(b.dy) >= 2) moved++;
    });
    // (the background's drift in all, and how often it really moved: a tripod's shake and noise of a pixel either way
    // doesn't add up to a moving camera)
    return (x1 - x0) / w < 0.05 && (y1 - y0) / h < 0.05 && moved < 0.1 * bg.length;
  }
  function backgroundMoves(frames, track) {
    frames._bgs ||= new Map();
    if (frames._bgs.has(track)) return frames._bgs.get(track);   // (worked out once for each person followed)
    const g = frames.grey, w = frames.gw, h = frames.gh, out = [{dx: 0, dy: 0, sad: 0, cut: false}];
    if (!g?.length) return frames.map(() => ({dx: 0, dy: 0, sad: 0, cut: false}));
    for (let f = 1; f < g.length; f++) {
      const p = track?.[f] || track?.[f - 1];
      out.push(bgShift(g[f - 1], g[f], w, h, p ? boxOf(p.img) : null));
    }
    const sads = out.map(o => o.sad).filter(isFinite).sort((x, y) => x - y), med = sads[Math.floor(sads.length / 2)] || 0;
    out.forEach((o, k) => { o.cut = (!frames.cutsKnown && o.sad > Math.max(30, 4 * med)) || !!frames.cuts?.has(k); });   // (a cut: one the cut search found or one marked; 0.51: only where it hasn't looked, far more different than frames usually are, which a flash can be too)
    frames._bgs.set(track, out);
    return out;
  }
  // whether the camera looks to have gone round them while they turned: the background sliding sideways in the
  // frames where their facing changes
  function orbitLikely(frames, track, motion) {
    const bg = backgroundMoves(frames, track);
    let slide = 0, n = 0;
    for (let f = 1; f < motion.turn.length; f++) {
      if (Math.abs(motion.turn[f] - motion.turn[f - 1]) < 20 || bg[f].cut) continue;   // (turning: 0.02 rad a frame or more)
      slide += Math.abs(bg[f].dx); n++;
    }
    return n >= 4 && slide / n > 1.2;
  }
  // the camera track: each frame's turn, zoom, pan and height, from the scene's camera as it is now
  // (a copy made again starts from the scene's own camera, not from wherever the last copy had left it: a track's
  // first frame is that camera; in orbit mode the camera looks at the lead Sim's hips, so it goes round them)
  function cameraFrom(track, frames, motion, orbit, at, lead, ref0 = null) {
    const T = S.scene.camtrack, now = cam();
    const c0 = T ? {yaw: T.yaw[0], pitch: T.pitch, zoom: T.zoom[0], lift: T.lift[0], pan: [T.px[0], T.py[0]]} : {...now, pan: [...now.pan]};
    // (0.75: ref0.centre, a music video's: the camera centred on the lead Sim, as in orbit mode, since several Sims
    // stand apart and the scene's camera looks at none of them in particular)
    const hip0 = (orbit || ref0?.centre) && lead && worldOf(lead, "pelvis"), b = S.view?.camera?.base;
    if (hip0 && b) { c0.pan = [hip0[0] - b[0], hip0[1]]; c0.lift = hip0[2] - b[1]; }
    const n = motion.lift.length, W = frames.vw || 1, H = frames.vh || 1, bg = backgroundMoves(frames, track);
    const lt = lead?.rec?.place?.turn || 0, lc = Math.cos(lt), ls = Math.sin(lt);   // (the lead's travel, from their own space into the room's)
    const travelAt = f => motion.x && !orbit ? [(lc * motion.x[f] - ls * motion.y[f]) / 1000, (ls * motion.x[f] + lc * motion.y[f]) / 1000] : [0, 0];
    const fe = {zoom: oneEuro(MOTION_FPS, 0.8, 0.2), px: oneEuro(MOTION_FPS, 0.8, 0.2), py: oneEuro(MOTION_FPS, 0.8, 0.2), lift: oneEuro(MOTION_FPS, 0.8, 0.2), yaw: oneEuro(MOTION_FPS, 1, 0.3)};
    const out = {at, fps: MOTION_FPS, pitch: c0.pitch, yaw: [], zoom: [], px: [], py: [], lift: []};
    let ref = ref0 ? {hgt: ref0.hgt, fromMid: [...ref0.fromMid]} : null, last = null;   // (0.75: ref0, the music video's: one framing for every part of a song)
    for (let f = 0; f < n; f++) {
      const p = track[f] || last;
      if (bg[f]?.cut) for (const k in fe) fe[k].reset();   // (a cut: no smoothing across it)
      if (!p) { for (const k of ["yaw", "zoom", "px", "py", "lift"]) out[k].push(out[k].length ? out[k].at(-1) : (k === "yaw" ? c0.yaw : k === "zoom" ? c0.zoom : k === "px" ? c0.pan[0] : k === "py" ? c0.pan[1] : c0.lift)); continue; }
      last = p;
      const bx = boxOf(p.img), hgt = Math.max(0.05, bx[3] - bx[1]), hip = hipOf(p);
      // (where they are from the middle of the picture, in their own body heights, so a zoom alone doesn't move them)
      const fromMid = [(hip[0] - 0.5) * W / H / hgt, (hip[1] - 0.5) / hgt];
      ref ||= {hgt, fromMid};
      const yaw = c0.yaw + (orbit ? (motion.turn[f] - motion.turn[0]) / 1000 : 0);   // (0.55: from the scene's camera as it is)
      const zr = ref0?.centre ? [0.1, 30] : [0.25, 4];   // (0.75: a music video's close-ups come in far closer than one clip's steps)
      const zoom = Math.max(ZOOM[0], Math.min(ZOOM[1], c0.zoom * Math.max(zr[0], Math.min(zr[1], hgt / ref.hgt))));
      const dxb = fromMid[0] - ref.fromMid[0], dyb = fromMid[1] - ref.fromMid[1];
      out.yaw.push(fe.yaw.f(yaw)); out.zoom.push(fe.zoom.f(zoom));
      // (0.27) a Sim that travels across the floor is followed, and the person's place in the picture is laid on top: a
      // camera that tracked the dancer keeps them where they were in shot, a still one lets them cross it
      const tw = travelAt(f);
      out.px.push(fe.px.f(c0.pan[0] + tw[0] + dxb * SIM_HEIGHT * Math.cos(yaw))); out.py.push(fe.py.f(c0.pan[1] + tw[1] - dxb * SIM_HEIGHT * Math.sin(yaw)));
      out.lift.push(fe.lift.f(c0.lift + dyb * SIM_HEIGHT + (ref0?.centre ? (motion.lift[f] || 0) / 1000 : 0)));   // (0.75: centred on the lead, so their hips' rise and fall is followed as their travel is)
    }
    for (const k of ["yaw", "zoom", "px", "py", "lift"]) out[k] = out[k].map(v => Math.round(v * 1000) / 1000);
    return out;
  }
  // the scene's camera as its copied track has it at this moment (before it starts and after it ends: none, so camera
  // points and the camera moved by hand work there)
  function camTrackAt(at) {
    const T = S.scene.camtrack;
    if (!T || at < T.at || at > T.at + (T.zoom.length - 1) / T.fps + 1e-6) return null;
    const n = T.zoom.length, f = Math.min(n - 1, (at - T.at) * T.fps), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, mix = k => T[k][f0] + (T[k][f1] - T[k][f0]) * w;
    return {yaw: mix("yaw"), pitch: T.pitch, zoom: mix("zoom"), lift: mix("lift"), pan: [mix("px"), mix("py")]};
  }

  // ---------------------------------------------------------------- Copy movement from a video (step 10)
  // MediaPipe's pose model (studio/vendor/mediapipe, Apache 2.0) finds the people in each frame, in the page: the video
  // never leaves the PC. S3.fromPoints turns one person's points into bone turns on the chosen Sim, kept as that Sim's
  // copied movement on the timeline (15 frames a second, up to 30 seconds).
  const MOTION_FPS = 15, MOTION_MAX = 30;
  const MOTION_BONES = ["pelvis", "spine0", "spine1", "spine2", "neck", "head", "l_upperarm", "l_forearm", "l_hand", "r_upperarm", "r_forearm", "r_hand",
                        "l_thigh", "l_calf", "l_foot", "r_thigh", "r_calf", "r_foot"];
  const SPEEDS = [[0.5, "Half speed"], [1, "As filmed"], [1.5, "One and a half times"], [2, "Twice as fast"]];
  const MV = {job: null, url: "", used: false, token: null};
  // (0.19) thresholds of 0.3, as MediaPipe's own guidance suggests for small or unusual poses; the picture model for
  // close looks at a small person is a second one, in IMAGE mode
  // (0.27) how the analysis runs (the measuring harness switches these to compare)
  const CAPTURE = {heavy: true, smooth: true, body: true, depth: true, anchor: true, second: true, ease: true, facing: true,   // (0.58: second, the second look; ease, lost limbs easing to a relaxed stance)
                   palm: true, natural: true, wrist: true, seat: true, match: true, mirrorMoves: true, partnerMoves: true, pairs: true, pace: 0.5};   // (0.87: the wrist turned by the hand reader's palm, hands as a mix of the game's shapes, wrists eased into the game's range)
  const MAX_SCENE_MOTION = 400000;   // (numbers in all the Sims' copied movement: studio_server.py's MAX_SCENE_MOTION)
  // (0.27) heavy: MediaPipe's most accurate pose model, for each person's own close look (slower; the search for people
  // keeps the full one)
  async function poseModel(mode = "VIDEO", numPoses = 4, heavy = false) {
    return mpTask("PoseLandmarker",
      {baseOptions: {modelAssetPath: `/studio/mp/pose_landmarker_${heavy ? "heavy" : "full"}.task`, delegate: "CPU"}, runningMode: mode, numPoses,   // (CPU: no extra 3D context next to Scene's own)
       minPoseDetectionConfidence: 0.3, minPosePresenceConfidence: 0.3, minTrackingConfidence: 0.3});
  }
  // (0.35) the pose model in workers (mpworker.js): finding people runs off the page, and several looks run at once,
  // one worker each (count of them; VIDEO mode keeps to one, as its frames must come in order). Each detect takes a
  // picture (canvas or video, copied as it is when called) and answers {landmarks, worldLandmarks} as MediaPipe does.
  // Where a worker can't start, the page's own model does the same, so nothing else changes.
  async function poseWorkers(mode, numPoses, heavy = false, count = 1) {
    const kind = mode + (heavy ? "-heavy" : "");
    poseWorkers.bad ||= new Set();   // (the kinds that couldn't start in a worker this visit: the page's model for those)
    if (typeof Worker === "function" && !poseWorkers.bad.has(kind)) {
      const ws = [];
      try {
        for (let i = 0; i < (mode === "VIDEO" ? 1 : count); i++) {
          const w = new Worker("/studio/mpworker.js", {type: "module"}), pend = new Map();
          let seq = 0;
          w.onmessage = e => { const p = pend.get(e.data.id); if (p) { pend.delete(e.data.id); e.data.err ? p.no(new Error(e.data.err)) : p.ok(e.data); } };
          w.onerror = e => { e.preventDefault?.(); for (const p of pend.values()) p.no(new Error(e.message || "the worker stopped")); pend.clear(); };
          // (a worker that stops without a word, as one the browser closes for memory can, mustn't leave the search
          // waiting for ever: each answer has a time limit)
          const ask = (msg, give = [], ms = 60000) => new Promise((ok, no) => {
            const id = ++seq, tm = setTimeout(() => { if (pend.delete(id)) no(new Error("the pose model stopped answering")); }, ms);
            pend.set(id, {ok: v => { clearTimeout(tm); ok(v); }, no: e => { clearTimeout(tm); no(e); }});
            w.postMessage({...msg, id}, give);
          });
          ws.push({w, ask, pend});
          await ask({op: "init", mode, numPoses, heavy});
        }
        const pts = list => list.map(L => L.map(([x, y, z, v]) => ({x, y, z, visibility: v})));
        const run = async (img, ts) => {
          const bmp = await createImageBitmap(img), one = ws.reduce((a, b) => (b.pend.size < a.pend.size ? b : a));   // (the least busy)
          const r = await one.ask({op: "detect", bmp, ts}, [bmp], 30000);
          return {landmarks: pts(r.img), worldLandmarks: pts(r.world)};
        };
        return {detect: img => run(img), detectForVideo: (img, ts) => run(img, ts), close: () => ws.forEach(x => x.w.terminate()), workers: ws.length};
      } catch (e) {
        ws.forEach(x => x.w.terminate());
        poseWorkers.bad.add(kind);   // (not here: the page's own model for this kind from now on)
      }
    }
    const m = await poseModel(mode, numPoses, heavy);
    return {detect: async img => m.detect(img), detectForVideo: async (img, ts) => m.detectForVideo(img, ts), close: () => m.close(), workers: 0};
  }
  // a frame: seeked (the frame is ready to draw then; requestVideoFrameCallback doesn't come for a paused video that
  // isn't painted, so it isn't waited for)
  const seekTo = (v, t) => new Promise(ok => {
    if (v instanceof HTMLCanvasElement) return ok();   // (0.30: a photo, read as a video that stands still)
    let done = false;
    const end = () => { if (!done) { done = true; clearTimeout(tm); ok(); } };
    const tm = setTimeout(end, 4000);
    v.addEventListener("seeked", end, {once: true});
    v.currentTime = t;
  });
  // (0.51) The cuts in an edited video. Every frame where the browser can decode the file itself (an MP4, through
  // WebCodecs and mp4box.js: several times quicker than moving a video along, and to the frame); else a frame every
  // tenth of a second as before. Each frame is a small grey copy with its light evened out (its average and spread made
  // the same), so a flash, strobe or lighting change doesn't look like a new picture; black frames between shots are
  // left out. A cut is a change far bigger than round it, the largest near it, where the few frames before and the few
  // after differ on average too (lightning inside one shot averages out), and the picture doesn't come back a moment
  // later (a flash). Tried on the owner's Vroom Vroom video against hand-checked frames (scratch notes): 21 of 23
  // disputed real cuts found (the old way 3), 12 of 30 lighting changes taken for cuts (the old way 19), and all 81
  // cuts both ways agreed on kept. Seconds into the video, to a hundredth; null if stopped.
  const CUT = {min: 0.35, rel: 3, win: 0.5, avg: 0.2, peak: 0.08, avgMin: 0.35, flash: 0.3, flashAbs: 0.45, flashRel: 0.5, w: 64};   // (avg, peak, win, flash: seconds)
  const greyOf = d => {   // (RGBA to light, evened out: null for a black frame)
    const N = d.length >> 2, g = new Float32Array(N);
    let s = 0, s2 = 0;
    for (let q = 0; q < N; q++) { const y = (d[4 * q] * 77 + d[4 * q + 1] * 150 + d[4 * q + 2] * 29) / 256; g[q] = y; s += y; s2 += y * y; }
    const m = s / N, sd = Math.sqrt(Math.max(0, s2 / N - m * m));
    if (m < 12 && sd < 4) return null;
    const k = 1 / Math.max(sd, 4);
    for (let q = 0; q < N; q++) g[q] = (g[q] - m) * k;
    return g;
  };
  const meanAbs = (a, b) => { let s = 0; for (let q = 0; q < a.length; q++) s += Math.abs(a[q] - b[q]); return s / a.length; };
  const evened = xs => {   // (the average of several evened-out frames, evened out again)
    const n = xs[0].length, o = new Float32Array(n);
    for (const x of xs) for (let q = 0; q < n; q++) o[q] += x[q] / xs.length;
    let s = 0, s2 = 0; for (let q = 0; q < n; q++) { s += o[q]; s2 += o[q] * o[q]; }
    const m = s / n, sd = Math.sqrt(Math.max(1e-6, s2 / n - m * m));
    for (let q = 0; q < n; q++) o[q] = (o[q] - m) / sd;
    return o;
  };
  // the cuts among frames [{t, x (evened-out grey, or null if black)}], in order
  function cutsFrom(fr) {
    const ks = fr.map((f, k) => (f.x ? k : -1)).filter(k => k >= 0);
    if (ks.length < 3) return [];
    const fps = (ks.length - 1) / Math.max(1e-3, fr[ks[ks.length - 1]].t - fr[ks[0]].t);
    const d = new Map();
    for (let i = 1; i < ks.length; i++) d.set(ks[i], [meanAbs(fr[ks[i]].x, fr[ks[i - 1]].x), ks[i - 1]]);
    const kd = ks.slice(1), W = Math.max(5, Math.round(CUT.win * fps)), L = Math.round(CUT.flash * fps), out = [];
    const AV = Math.max(3, Math.round(CUT.avg * fps)), PK = Math.max(1, Math.round(CUT.peak * fps));
    kd.forEach((k, i) => {
      const [dk, a] = d.get(k);
      const near = kd.slice(Math.max(0, i - W), i + W + 1).filter(j => j !== k).map(j => d.get(j)[0]).sort((x, y) => x - y), med = near.length ? near[near.length >> 1] : 0;
      if (!(dk > Math.max(CUT.min, CUT.rel * med))) return;
      if (kd.slice(Math.max(0, i - PK), i + PK + 1).some(j => j !== k && d.get(j)[0] > dk)) return;   // (the largest near it)
      const ii = i + 1, A = ks.slice(Math.max(0, ii - AV), ii).map(j => fr[j].x), B = ks.slice(ii, ii + AV).map(j => fr[j].x);
      if (A.length && B.length && meanAbs(evened(A), evened(B)) < CUT.avgMin) return;   // (the same on average: lightning, not a new shot)
      let later = null;
      for (let j = k + L; j < Math.min(fr.length, k + L + 4) && !later; j++) later = fr[j].x;
      if (later && meanAbs(later, fr[a].x) < Math.min(CUT.flashAbs, CUT.flashRel * dk)) return;   // (back as it was: a flash)
      out.push(Math.round((fr[k].t - 0.001) * 1000) / 1000);   // (just before the new shot's first frame, to a thousandth)
    });
    return out;
  }
  // (0.51) mp4box.js (GPAC, BSD-3-Clause; vendored and pinned as the pose model's files are): reads an MP4's video
  // samples for the browser's own decoder
  let mp4boxP = null;
  const mp4box = () => (mp4boxP ||= new Promise((ok, no) => {
    if (window.MP4Box) return ok(window.MP4Box);
    const s = document.createElement("script");
    s.src = "/studio/mp/mp4box.all.min.js";
    s.onload = () => (window.MP4Box ? ok(window.MP4Box) : no(new Error("its reader didn't start")));
    s.onerror = () => { mp4boxP = null; no(new Error("its reader didn't load")); };
    document.head.appendChild(s);
  }));
  // every frame from t0 to t1 of an MP4 (a File, or the tracker's own copy by its address), small and with its light
  // evened out, decoded by the browser (WebCodecs); null if that can't be done here (WebM, an odd file, an old
  // browser): the caller then moves a video along instead
  async function framesDecoded(src, t0, t1, job) {
    if (typeof VideoDecoder === "undefined" || !src) return null;
    let buf;
    try { buf = src instanceof Blob ? await src.arrayBuffer() : /^\/api\/studio\/video\?/.test(src) ? await (await fetch(src)).arrayBuffer() : null; } catch { return null; }
    if (!buf || job.off) return null;
    const MP4Box = await mp4box().catch(() => null);
    if (!MP4Box) return null;
    const file = MP4Box.createFile();
    let info = null, bad = false;
    file.onReady = i => { info = i; }; file.onError = () => { bad = true; };
    try { buf.fileStart = 0; file.appendBuffer(buf); file.flush(); } catch { return null; }
    const tr = info?.videoTracks?.[0];
    if (bad || !tr) return null;
    const entry = file.getTrackById(tr.id)?.mdia?.minf?.stbl?.stsd?.entries?.[0], box = entry && (entry.avcC || entry.hvcC || entry.vpcC || entry.av1C);
    let description;
    try { if (box) { const DS = window.DataStream || MP4Box.DataStream, ds = new DS(undefined, 0, DS.BIG_ENDIAN); box.write(ds); description = new Uint8Array(ds.buffer, 8); } } catch { return null; }   // (its DataStream is the page's own global)
    const config = {codec: tr.codec, codedWidth: tr.video.width, codedHeight: tr.video.height, ...(description ? {description} : {})};
    try { if (!(await VideoDecoder.isConfigSupported(config)).supported) return null; } catch { return null; }
    // (the file's own times start where its edit list says: as the video shows them, its first frame at 0)
    const trak = file.getTrackById(tr.id), shift = (trak?.edts?.elst?.entries || []).find(e => e.media_time >= 0)?.media_time || 0;
    const samples = [];
    file.onSamples = (id, user, got) => { for (const x of got) samples.push(x); };
    try { file.setExtractionOptions(tr.id, null, {nbSamples: 1e9}); file.start(); file.flush(); } catch { return null; }
    if (!samples.length) return null;
    const ts = x => (x.cts - shift) / x.timescale;
    let first = 0;   // (from the key frame at or before t0)
    for (let k = 0; k < samples.length; k++) { if (samples[k].is_sync && ts(samples[k]) <= t0 + 1e-6) first = k; if (ts(samples[k]) > t0) break; }
    const w = CUT.w, h = Math.max(8, Math.round(w * tr.video.height / Math.max(1, tr.video.width)));
    const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
    const g = cv.getContext("2d", {willReadFrequently: true}), out = [];
    let failed = false;
    const dec = new VideoDecoder({
      output: f => {
        try {
          const t = f.timestamp / 1e6;
          if (t >= t0 - 1e-3 && t <= t1 + 1e-3) { g.drawImage(f, 0, 0, w, h); out.push({t, x: greyOf(g.getImageData(0, 0, w, h).data)}); }
        } finally { f.close(); }
      },
      error: () => { failed = true; },
    });
    try {
      dec.configure(config);
      const last = samples.findIndex(x => ts(x) > t1 + 1);   // (a second past the end: frames come out of order)
      const end = last < 0 ? samples.length : last;
      for (let k = first; k < end; k++) {
        if (job.off) return null;
        if (failed) return null;
        while (dec.decodeQueueSize > 12 && !failed) await new Promise(r => { dec.addEventListener("dequeue", r, {once: true}); setTimeout(r, 50); });   // (its own dequeue event: timers alone are slowed to once a second in a hidden window)
        const x = samples[k];
        dec.decode(new EncodedVideoChunk({type: x.is_sync ? "key" : "delta", timestamp: Math.round(1e6 * ts(x)), duration: Math.round(1e6 * x.duration / x.timescale), data: x.data}));
        x.data = null;   // (let go: the decoder has its own copy)
        if (k % 30 === 0) job.tick?.(k - first + 1, end - first);
      }
      await dec.flush();
    } catch { return null; }
    finally { try { dec.close(); } catch {} }
    if (failed || job.off) return null;
    return out.sort((a, b) => a.t - b.t);
  }
  async function findCuts(url, t0, t1, job, src = null) {
    const fast = await framesDecoded(src, t0, t1, job).catch(() => null);
    if (job.off) return null;
    if (fast?.length > 2) return cutsFrom(fast);
    // (where the browser can't decode the file itself: a copy of the video of its own, moved along a tenth of a second
    // at a time, then a closer look round each cut at a fortieth)
    const v = document.createElement("video");
    v.muted = true; v.preload = "auto"; v.src = url;
    try {   // (0.74: a time limit, and the copy let go if it never opens)
      await new Promise((ok, no) => {
        v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open"));
        setTimeout(() => no(new Error("the video took too long to open")), 20000);
      });
    } catch (e) { v.removeAttribute("src"); v.load(); throw e; }
    if (job.off) { v.removeAttribute("src"); v.load(); return null; }
    const STEP = 0.1, w = CUT.w, h = Math.max(8, Math.round(w * v.videoHeight / Math.max(1, v.videoWidth)));
    const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
    const g = cv.getContext("2d", {willReadFrequently: true});
    const grab = () => { g.drawImage(v, 0, 0, w, h); return greyOf(g.getImageData(0, 0, w, h).data); };
    const n = Math.max(2, Math.floor((t1 - t0) / STEP) + 1), fr = [];
    try {
      for (let k = 0; k < n; k++) {
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
        if (job.off) return null;
        const t = t0 + k * STEP;
        await seekTo(v, t);
        fr.push({t, x: grab()});
        job.tick?.(k + 1, n);
      }
      const out = [];
      for (const c of cutsFrom(fr)) {   // (each to within a frame: the biggest change in a closer look either side)
        if (job.off) return null;
        let prevF = null, best = c, bestD = -1;
        for (let j = 0; j <= 6; j++) {
          const t = Math.max(0, c - 0.075 + j * 0.025);
          await seekTo(v, t);
          const cur = grab();
          if (prevF && cur) { const dd = meanAbs(cur, prevF); if (dd > bestD) { bestD = dd; best = t - 0.001; } }
          if (cur) prevF = cur;
        }
        out.push(Math.round(best * 1000) / 1000);
      }
      return out;
    } finally { v.removeAttribute("src"); v.load(); }
  }
  const boxOf = img => {   // (a person's box in the picture, 0 to 1, from their points)
    const xs = img.map(q => q[0]), ys = img.map(q => q[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  };
  // a square of the frame looked at close, drawn bigger: every pose in it, put back in the frame's own terms (the world
  // points are about the hips, so they stand as they are)
  const CROP = 384, MAX_PEOPLE = 6, PERSON_COLOURS = ["#4fc3f7", "#ffb74d", "#aed581", "#f06292", "#ce93d8", "#fff176"];   // (0.29: six people followed at once, up from four: a crowd of five had one left out and the others swapping)
  // (0.35) the place looked at can be an upright box (sw by sh), not only a square: drawn in the middle of the square
  // crop with black either side, so a tall person's look isn't widened to take in the people beside them
  // (0.35: answers a promise; each look has its own small canvas, as several run at once)
  async function lookClose(v, cx, cy, side, model, sh = side, lift = false, flip = false) {
    const cv = document.createElement("canvas"); cv.width = cv.height = CROP;
    const W = v.videoWidth, H = v.videoHeight, sw = side, big = Math.max(sw, sh), x0 = cx - big / 2, y0 = cy - big / 2, g = cv.getContext("2d");
    g.fillStyle = "#000"; g.fillRect(0, 0, CROP, CROP);
    const k = CROP / big, ax = cx - sw / 2, ay = cy - sh / 2;
    if (lift) g.filter = "brightness(2.2) contrast(1.3)";   // (0.52: brightened: dark clothes on a dark background show up)
    if (flip) { g.translate(CROP, 0); g.scale(-1, 1); }   // (0.58: the picture mirrored, its answer mirrored back: a second opinion on left and right)
    g.drawImage(v, ax, ay, sw, sh, (ax - x0) * k, (ay - y0) * k, sw * k, sh * k);
    g.setTransform(1, 0, 0, 1, 0, 0); g.filter = "none";
    const r = await model.detect(cv);
    const back = arr => flip ? arr.map((_, i) => arr[MIRROR_PT[i]]) : arr;
    return (r.landmarks || []).map((L, j) => r.worldLandmarks?.[j] && {w: back(r.worldLandmarks[j].map(q => [flip ? -q.x : q.x, q.y, q.z, q.visibility ?? 1])),
      img: back(L.map(q => [(x0 + (flip ? 1 - q.x : q.x) * big) / W, (y0 + q.y * big) / H]))}).filter(Boolean);
  }
  // (0.58) each of the pose model's 33 points and its other-side partner (left eye and right eye, and so on)
  const MIRROR_PT = Array.from({length: 33}, (_, i) => i);
  [[1, 4], [2, 5], [3, 6], [7, 8], [9, 10], [11, 12], [13, 14], [15, 16], [17, 18], [19, 20], [21, 22], [23, 24], [25, 26], [27, 28], [29, 30], [31, 32]].forEach(([a, b]) => { MIRROR_PT[a] = b; MIRROR_PT[b] = a; });
  const hipOf = p => [(p.img[23][0] + p.img[24][0]) / 2, (p.img[23][1] + p.img[24][1]) / 2];
  // (what they're wearing tells people apart when they're close together: the average colour of nine points on the
  // torso, between the shoulders and the hips, from a small copy of the frame)
  // (0.29) and four places, not one: the torso, the hair (above the face), the thighs and the shins, so two people in
  // the same top are still told apart by their hair, trousers or shoes. [torso, hair, thighs, shins], each an
  // [r, g, b] or null where that part is out of the picture.
  function colourOf(p, fc) {
    if (!fc || p.img.length < 29) return null;
    const g = fc.getContext("2d", {willReadFrequently: true}), d = fc._px || (fc._px = g.getImageData(0, 0, fc.width, fc.height).data);
    const avg = pts => {
      const out = [0, 0, 0]; let n = 0;
      for (const [px, py] of pts) {
        const x = Math.round(px * fc.width), y = Math.round(py * fc.height);
        if (x < 0 || y < 0 || x >= fc.width || y >= fc.height) continue;
        const o = 4 * (y * fc.width + x);
        out[0] += d[o]; out[1] += d[o + 1]; out[2] += d[o + 2]; n++;
      }
      return n >= Math.max(2, pts.length / 3) ? out.map(c => c / n) : null;
    };
    const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], I = p.img, torso = [];
    for (const u of [0.25, 0.5, 0.75]) for (const w of [0.25, 0.5, 0.75]) torso.push(lerp(lerp(I[11], I[12], u), lerp(I[23], I[24], u), w));
    const sh = lerp(I[11], I[12], 0.5), up = [I[0][0] - sh[0], I[0][1] - sh[1]];   // (from the shoulders' middle to the nose, and on past it: the hair)
    const hair = [0.6, 0.8].flatMap(t => [-0.15, 0, 0.15].map(o => [I[0][0] + up[0] * t + o * (I[8][0] - I[7][0]), I[0][1] + up[1] * t + o * (I[8][1] - I[7][1])]));
    const thighs = [[23, 25], [24, 26]].flatMap(([a, b]) => [0.3, 0.6].map(t => lerp(I[a], I[b], t)));
    const shins = [[25, 27], [26, 28]].flatMap(([a, b]) => [0.4, 0.7].map(t => lerp(I[a], I[b], t)));
    const handsUp = I[15][1] < I[0][1] || I[16][1] < I[0][1];   // (a hand above the face covers the hair: not sampled then)
    const out = [avg(torso), handsUp ? null : avg(hair), avg(thighs), avg(shins)];
    return out.some(Boolean) ? out : null;
  }
  // how different two people's colours are (0 the same; over 90 clearly someone else): the parts both show, mostly
  // their average, the most different part counting a quarter (it tells apart people in the same top, but one part
  // caught wrongly, as hair against the wall behind, mustn't decide). A plain [r, g, b] is a torso.
  const colourGap = (a, b) => {
    if (!a || !b) return null;   // (unknown: not the same as identical)
    const A = typeof a[0] === "number" ? [a] : a, B = typeof b[0] === "number" ? [b] : b, wt = [1, 0.6, 1, 0.7], ds = [];
    for (let k = 0; k < Math.min(A.length, B.length); k++) if (A[k] && B[k]) ds.push(wt[k] * Math.hypot(A[k][0] - B[k][0], A[k][1] - B[k][1], A[k][2] - B[k][2]));
    return ds.length ? 0.75 * ds.reduce((x, y) => x + y, 0) / ds.length + 0.25 * Math.max(...ds) : null;
  };
  // a person's colours kept up to date: each part blended in as it's seen (a part out of the picture keeps its last)
  const blendColour = (old, now, k = 0.2) => {
    if (!now) return old; if (!old) return now;
    const O = typeof old[0] === "number" ? [old] : old, N = typeof now[0] === "number" ? [now] : now;
    return Array.from({length: Math.max(N.length, O.length)}, (_, j) => N[j] && O[j] ? O[j].map((v, q) => (1 - k) * v + k * N[j][q]) : N[j] || O[j] || null);
  };
  // (0.29) a pose that can't be a body: a limb in the picture far longer than the torso (a stray line to the floor
  // when the model has half a person). asp: the picture's width over its height, so lengths across and up-down are
  // measured alike (in a tall video, 0.1 across is far shorter than 0.1 up)
  const sanePose = (p, asp, torso = 0) => {
    const I = p.img, d = (a, b) => Math.hypot((a[0] - b[0]) * asp, a[1] - b[1]);
    const t = Math.max(torso, d([(I[11][0] + I[12][0]) / 2, (I[11][1] + I[12][1]) / 2], [(I[23][0] + I[24][0]) / 2, (I[23][1] + I[24][1]) / 2]),
      1.4 * d(I[11], I[12]), d(I[23], I[25]), d(I[24], I[26]), 0.02);   // (or the shoulders, or a thigh: a bow shrinks the torso, not those)
    return [[11, 13], [13, 15], [12, 14], [14, 16], [23, 25], [25, 27], [24, 26], [26, 28]].every(([a, b]) => d(I[a], I[b]) < 1.3 * t);
  };
  // each frame's people: [{id, w: 33 points in metres [x, y, z, how sure], img: the same 33 in the picture [x, y], 0 to 1}]
  // (0.19) The model alone finds only one of several people close together, and not the same one each frame. So once
  // someone is found they get a close look of their own in every frame (a square round where they're heading, the pose
  // nearest its middle kept), which holds who is who through crowds and crossings; the whole frame, and every two
  // seconds a sweep of overlapping squares, find anyone new (up to 4 at once).
  // cuts (0.29): frame numbers where the video cuts to another shot. Where it does, no one is looked for where they
  // were (they may be anywhere now): the whole frame is searched again, and someone found is the person from before
  // the cut whose clothes they match, if anyone's do.
  const STOPPED = Symbol("stopped");
  // (0.52) pins: the player's clicks, [{who (0 to 5), k (frame), x, y (0 to 1 in the picture)}]. At a pinned frame
  // the person clicked takes that number (whoever had it gives it up), so they keep it across cuts and swaps; if no
  // one is found there, the spot is looked at close (brightened as well). A clicked person is looked at brightened
  // too whenever the ordinary look misses them. Their numbers are 0 to 5; everyone else's start at 100.
  async function bodyPoints(v, from, n, step, job, cuts = [], cutsKnown = false, pins = []) {
    let full = null, near = null, fine = null;
    const cutSet = new Set(cuts), before = [];
    const W = v.videoWidth, H = v.videoHeight, people = [], keep = Math.max(2, Math.round(1.5 / step));
    const fc = document.createElement("canvas"); fc.width = 160; fc.height = Math.max(1, Math.round(160 * H / W));
    let nextId = pins.length ? 100 : 0;
    const pinsAt = new Map();
    for (const p of pins) if (p.k >= 0 && p.k < n) { if (!pinsAt.has(p.k)) pinsAt.set(p.k, []); pinsAt.get(p.k).push(p); }
    const shotOf = k => { let s = 0; for (const c of cutSet) if (c <= k && c > s) s = c; return s; };
    const shotPinned = (k, who) => pins.some(p => p.who === who && shotOf(p.k) === shotOf(k));   // (a click for them in this shot: it decides, not the clothes)
    const applyPins = async (k, list, found, out) => {
      const taken = new Set();   // (two clicks here on one person: the first has them)
      const forget = who => { for (let j = before.length - 1; j >= 0; j--) if (before[j].id === who) before.splice(j, 1); };   // (no longer waiting to come back after the cut)
      for (const pin of list) {
        let best = null, bd = 1e9;
        for (const p of found) {   // (only someone the click is on: their outline, a little wider; else the spot is looked at)
          if (taken.has(p)) continue;
          const b = boxOf(p.img), mx = 0.1 * (b[2] - b[0]), my = 0.05 * (b[3] - b[1]);
          if (pin.x < b[0] - mx || pin.x > b[2] + mx || pin.y < b[1] - my || pin.y > b[3] + my) continue;
          const h = hipOf(p), d = Math.abs(h[0] - pin.x) / Math.max(0.02, torsoOf(p));
          if (d > 0.9) continue;   // (beside them, not on them: someone their box overlaps)
          if (d < bd) { bd = d; best = p; }
        }
        if (!best) {   // (no one there: a close look at the spot, the ordinary one and a brightened one)
          const tall = people.length ? Math.max(...people.map(P => (P.box[3] - P.box[1]) * H)) : 0.7 * H, side = Math.max(96, Math.min(H, 1.3 * tall));
          for (const lift of [false, true]) {
            const got = await lookClose(v, pin.x * W, pin.y * H, Math.max(64, 0.3 * side), fine, side, lift);   // (narrow: the one clicked, not the clearer one beside them)
            if (job.off) return STOPPED;
            const ok = got.filter(p => p.img.length === 33 && sanePose(p, W / H));
            let bd2 = 1.2;
            for (const p of ok) { const h = hipOf(p), d = Math.abs(h[0] - pin.x) / Math.max(0.02, torsoOf(p)); if (d < bd2 && !found.some(f => Math.abs(hipOf(f)[0] - h[0]) < 0.5 * torsoOf(p))) { bd2 = d; best = p; } }
            if (best) break;
          }
          if (!best) { (out.missed ||= []).push({k, who: pin.who}); forget(pin.who); continue; }   // (no one found there: offered to check again)
          best.col = colourOf(best, fc);
          const P = {id: nextId++, hip: hipOf(best), vel: [0, 0], box: boxOf(best.img), torso: torsoOf(best), lastK: k, col: best.col};
          people.push(P); best = {...best, id: P.id}; found.push(best);
        }
        const was = best.id, P = people.find(Q => Q.id === was), other = people.find(Q => Q.id === pin.who && Q !== P);
        taken.add(best); forget(pin.who);
        if (was === pin.who) { best.pinned = true; continue; }
        if (other) { other.id = was; for (const f of found) if (f.id === pin.who) f.id = was; }   // (whoever had the number gives it up)
        if (P) P.id = pin.who;
        for (const f of found) if (f === best || (f.id === was && f.img === best.img)) f.id = pin.who;
        best.id = pin.who; best.pinned = true;
      }
      out.pinned.set(k, list.map(p => p.who));
    };
    try {
      // (0.35: in workers, the close looks three at a time on a PC with 12 or more threads, else two or one)
      const many = Math.max(1, Math.min(3, Math.floor((navigator.hardwareConcurrency || 4) / 4)));
      const pools = await Promise.allSettled([poseWorkers("VIDEO", 4), poseWorkers("IMAGE", 3, false, Math.min(2, many))]);
      [full, near] = pools.map(p => p.value || null);   // (each that started, so the end closes it even if the other didn't)
      const failed = pools.find(p => p.status === "rejected");
      if (failed) throw failed.reason;
      fine = CAPTURE.heavy ? await poseWorkers("IMAGE", 2, true, many).catch(() => near) : near;   // (the heavy model not starting: the full one does it)
      const out = [];
      out.grey = []; out.gw = fc.width; out.gh = fc.height; out.vw = W; out.vh = H;   // (0.20: for the background's moves)
      out.cuts = cutSet; out.cutsKnown = cutsKnown;   // (0.51: the cut search's, which tells a flash from a cut, where it ran)
      out.picked = new Set(pins.map(p => p.who)); out.pinned = new Map();   // (0.52: who was picked, and the frames where (frame -> [who]))
      for (let k = 0; k < n; k++) {
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));   // (0.25: resting while the page is hidden)
        if (job.off) return null;
        const t = from + k * step;
        await seekTo(v, t);
        // (0.35) the whole frame, the sweep and everyone's close look asked for at once (each from where people were
        // last frame), then sorted out in order as before
        const whole = full.detectForVideo(v, Math.round(t * 1000) + 1);
        const cut = cutSet.has(k), sweeping = k % Math.max(1, Math.round(3 / step)) === 0 || (!people.length && k % 8 === 0) || cut;
        const sweepLooks = [];
        if (sweeping) {   // (the sweep: squares of 75% of the short side, a quarter overlapping)
          const side = 0.75 * Math.min(W, H), sx = Math.max(1, Math.ceil((W - side) / (side * 0.75)) + 1), sy = Math.max(1, Math.ceil((H - side) / (side * 0.75)) + 1);
          for (let i = 0; i < sx; i++) for (let j = 0; j < sy; j++)
            sweepLooks.push(lookClose(v, side / 2 + (sx > 1 ? i * (W - side) / (sx - 1) : (W - side) / 2), side / 2 + (sy > 1 ? j * (H - side) / (sy - 1) : (H - side) / 2), side, near));
          // (0.35) and the two edges on their own: someone half out of the picture at the side is missed in a square
          // that also holds a whole person (the model takes the whole one); a strip of the edge, the full height,
          // finds them (on the three-dancer clip, the one at the left edge went from rarely to about half the time)
          if (W < 1.2 * H) for (const ex of [0.225, 0.775]) sweepLooks.push(lookClose(v, ex * W, H / 2, 0.45 * W, near, H));
          else for (const ex of [0.15, 0.85]) sweepLooks.push(lookClose(v, ex * W, H / 2, 0.3 * W, near, H));
        }
        const goodPose = p => p.img.length === 33 && sanePose(p, W / H);
        const lookAt = cut ? [] : people.map(P => {   // (each one known: looked at close where they're heading)
          const gap = k - P.lastK, h = [P.hip[0] + P.vel[0] * gap, P.hip[1] + P.vel[1] * gap];
          // (0.29: missed for a frame or two, the box is a little bigger, as they may have moved further)
          // (0.35: an upright box round them, not a square as wide as they're tall: in a tall video a square round a
          // standing person took in their neighbours, and the model, picking the clearest, lost the one at the edge)
          const grow = 1 + 0.12 * Math.min(gap - 1, 5), bw = (P.box[2] - P.box[0]) * W, bh = Math.max((P.box[3] - P.box[1]) * H, out.picked.has(P.id) ? (P.tall || 0) * H : 0);   // (0.52: someone clicked: looked at their usual size)
          const lh = Math.max(48, 1.5 * bh * grow), lw = out.picked.has(P.id)
            ? Math.max(48, Math.min(0.6 * bh, Math.max(1.4 * bw, 0.3 * bh)) * grow)   // (0.52: someone clicked: just their own width, so a clearer neighbour isn't taken instead)
            : Math.max(48, Math.min(lh, Math.max(1.8 * bw, 0.6 * bh) * grow));
          return {P, gap, h, lw, lh};
        });
        const closeLooks = lookAt.map(L => lookClose(v, L.h[0] * W, L.h[1] * H, L.lw, fine, L.lh).then(got => got.filter(goodPose)));
        // (stopped while the looks are out: answered at once, without waiting for them)
        const orStop = p => new Promise((ok, no) => { const tm = setInterval(() => { if (job.off) { clearInterval(tm); ok(STOPPED); } }, 250); p.then(v => { clearInterval(tm); ok(v); }, e => { clearInterval(tm); no(e); }); });
        const all3 = await orStop(Promise.all([whole, Promise.all(sweepLooks), Promise.all(closeLooks)]));
        if (all3 === STOPPED) return null;
        const [r, swept, close1] = all3;
        // (0.27: the heavy model missed them in a blur: the full one has a look too)
        let close2 = fine === near ? close1 : await orStop(Promise.all(close1.map((got, q) => got.length ? got : lookClose(v, lookAt[q].h[0] * W, lookAt[q].h[1] * H, lookAt[q].lw, near, lookAt[q].lh).then(g => g.filter(goodPose)))));
        if (close2 === STOPPED) return null;
        if (out.picked.size && close2.some((got, q) => !got.length && out.picked.has(lookAt[q].P.id))) {   // (0.52: someone picked, missed: brightened)
          close2 = await orStop(Promise.all(close2.map((got, q) => got.length || !out.picked.has(lookAt[q].P.id) ? got : lookClose(v, lookAt[q].h[0] * W, lookAt[q].h[1] * H, lookAt[q].lw, fine, lookAt[q].lh, true).then(g => g.filter(goodPose)))));
          if (close2 === STOPPED) return null;
        }
        fc.getContext("2d", {willReadFrequently: true}).drawImage(v, 0, 0, fc.width, fc.height); fc._px = null;
        {
          const d = fc.getContext("2d", {willReadFrequently: true}).getImageData(0, 0, fc.width, fc.height).data, gr = new Uint8Array(fc.width * fc.height);
          for (let q = 0; q < gr.length; q++) gr[q] = (d[4 * q] * 77 + d[4 * q + 1] * 150 + d[4 * q + 2] * 29) >> 8;
          out.grey.push(gr); fc._px = d;
        }
        let dets = (r.worldLandmarks || []).map((w, p) => ({w: w.map(q => [q.x, q.y, q.z, q.visibility ?? 1]), img: (r.landmarks?.[p] || []).map(q => [q.x, q.y])}))
          .filter(p => p.img.length === 33);
        if (cut) { before.push(...people.filter(P => P.col)); people.length = 0; }   // (a cut: start looking afresh, remembering their clothes)
        for (const s of swept) dets.push(...s);
        const found = [];
        for (const [q, {P, gap, h}] of lookAt.entries()) {
          const got = close2[q];
          let best = null, bd = out.picked.has(P.id) ? 1.6 : 0.9;   // (0.52: someone clicked, looked at only their own width: a little further from where they were guessed to be)
          for (const p of got) {
            if (found.some(f => Math.hypot(hipOf(f)[0] - hipOf(p)[0], hipOf(f)[1] - hipOf(p)[1]) < 0.5 * Math.max(torsoOf(f), torsoOf(p)))) continue;   // (already someone's)
            if (out.picked.has(P.id) && P.tall && (boxOf(p.img)[3] - boxOf(p.img)[1]) < 0.5 * P.tall) continue;   // (0.52: a squashed half of them, the whole body crammed into the top: not taken)
            p.col = colourOf(p, fc);
            const cg = colourGap(p.col, P.col), mine = out.picked.has(P.id);
            if (cg > 90 && !mine) continue;   // (clearly someone else's clothes; 0.52: not for someone clicked, whose close look is only their own width, and whose colours a change of background shifts)
            const d = Math.hypot(hipOf(p)[0] - h[0], hipOf(p)[1] - h[1]) / Math.max(0.02, P.torso) + (mine ? Math.min(cg, 90) / 240 : cg / 120);
            if (d < bd) { bd = d; best = p; }
          }
          // (0.29) missed: their guessed place slows down rather than running on at their last speed, which carried the
          // next look further away each frame until they were lost for good
          if (!best) { P.vel = [P.vel[0] * 0.4, P.vel[1] * 0.4]; continue; }
          P.col = blendColour(P.col, best.col);
          const hp = hipOf(best);
          P.vel = [0.5 * P.vel[0] + 0.5 * (hp[0] - P.hip[0]) / gap, 0.5 * P.vel[1] + 0.5 * (hp[1] - P.hip[1]) / gap];
          Object.assign(P, {hip: hp, box: boxOf(best.img), torso: torsoOf(best), lastK: k});
          const bh2 = P.box[3] - P.box[1]; P.tall = Math.max(bh2, 0.97 * (P.tall || 0));   // (0.52: their usual height, slowly let go)
          found.push({...best, id: P.id});
        }
        for (const p of dets) {   // (anyone not already one of them: one of those missed a moment ago, else someone new)
          if (!sanePose(p, W / H)) continue;
          if (found.some(f => Math.hypot(hipOf(f)[0] - hipOf(p)[0], hipOf(f)[1] - hipOf(p)[1]) < 0.7 * Math.max(torsoOf(f), torsoOf(p)))) continue;
          const hp = hipOf(p);
          p.col ||= colourOf(p, fc);
          let back = null, bd = 1.5;
          for (const P of people) {
            if (P.lastK === k || (colourGap(p.col, P.col) > 90 && !out.picked.has(P.id))) continue;
            const gap = k - P.lastK, d = Math.hypot(hp[0] - (P.hip[0] + P.vel[0] * gap), hp[1] - (P.hip[1] + P.vel[1] * gap)) / Math.max(P.torso, torsoOf(p)) + colourGap(p.col, P.col) / 120;
            if (d < bd) { bd = d; back = P; }
          }
          if (back) {
            Object.assign(back, {hip: hp, box: boxOf(p.img), torso: torsoOf(p), lastK: k, col: blendColour(back.col, p.col)});
            found.push({...p, id: back.id});
            continue;
          }
          if (people.filter(P => k - P.lastK <= keep).length >= MAX_PEOPLE) continue;
          // (someone new: after a cut, the person from before it whose clothes they match, if anyone's do)
          let was = -1, wd = 55;
          before.forEach((B, j) => { if (people.some(Q => Q.id === B.id) || shotPinned(k, B.id)) return; const d = colourGap(p.col, B.col); if (d !== null && d < wd) { wd = d; was = j; } });
          const P = {id: was >= 0 ? before[was].id : nextId++, hip: hipOf(p), vel: [0, 0], box: boxOf(p.img), torso: torsoOf(p), lastK: k, col: was >= 0 ? blendColour(before[was].col, p.col) : p.col};
          if (was >= 0) before.splice(was, 1);
          people.push(P); found.push({...p, id: P.id});
        }
        if (pinsAt.has(k)) {   // (0.52: the player's clicks here)
          const pinned = await applyPins(k, pinsAt.get(k), found, out);
          if (pinned === STOPPED) return null;
        }
        for (let q = people.length - 1; q >= 0; q--) if (k - people[q].lastK > keep && !(out.picked.has(people[q].id) && k - people[q].lastK <= 3 * keep)) people.splice(q, 1);   // (0.52: someone picked is waited for longer)
        (out.light ||= []).push(lightOf(fc, found));   // (0.32: the frame's light, for Copy the lighting too)
        out.push(found);
        job.tick?.(k + 1, n);
      }
      return out;
    } finally { full?.close(); near?.close(); if (fine && fine !== near) fine.close(); }
  }
  // (0.32) a frame's light, from its small copy (fc) and the biggest person in it: where the main light comes from
  // (the torso's halves: brighter on the right means lit from the right), its
  // colour (the brighter side's), and the light all round (the whole picture's colour). [key x (screen right),
  // key y (towards the viewer), key z (up), key r, g, b, all-round r, g, b], colours 0 to 2 as Scene's lights are; or
  // null when no one's there.
  function lightOf(fc, ppl) {
    const d = fc?._px, w = fc?.width, h = fc?.height;
    if (!d || !ppl.length) return null;
    const p = ppl.reduce((a, b) => (boxOf(b.img)[3] - boxOf(b.img)[1] > boxOf(a.img)[3] - boxOf(a.img)[1] ? b : a));
    const I = p.img, xs = [11, 12, 23, 24].map(i => I[i][0]), ys = [11, 12, 23, 24].map(i => I[i][1]);
    const x0 = Math.max(0, Math.floor(Math.min(...xs) * w)), x1 = Math.min(w - 1, Math.ceil(Math.max(...xs) * w)), y0 = Math.max(0, Math.floor(Math.min(...ys) * h)), y1 = Math.min(h - 1, Math.ceil(Math.max(...ys) * h));
    if (x1 - x0 < 4 || y1 - y0 < 4) return null;
    const side = (ax, bx, ay, by) => { let s = [0, 0, 0], n = 0; for (let y = ay; y <= by; y++) for (let x = ax; x <= bx; x++) { const o = 4 * (y * w + x); s[0] += d[o]; s[1] += d[o + 1]; s[2] += d[o + 2]; n++; } return n ? s.map(c => c / n) : [0, 0, 0]; };
    const lum = c => 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2], mx = (x0 + x1) >> 1;
    const L = side(x0, mx, y0, y1), Rr = side(mx + 1, x1, y0, y1), all = side(0, w - 1, 0, h - 1);
    const lx = (lum(Rr) - lum(L)) / Math.max(1, lum(Rr) + lum(L));
    // (only across: top against bottom is fooled by clothes, a dark top over bare legs reading as light from below, so
    // the light's height is a ceiling's)
    const dir = M.unit([Math.max(-0.9, Math.min(0.9, 3 * lx)), 0.6, 0.55]);
    const bright = lum(Rr) > lum(L) ? Rr : L, scale = c => { const m = Math.max(1, ...c); return c.map(v => v / m); };
    const level = Math.min(1.2, lum(all) / 128);   // (a dark picture: dimmer all round)
    return [...dir, ...scale(bright).map(v => +(v * (0.9 + 0.8 * level)).toFixed(3)), ...scale(all).map(v => +(v * (0.25 + 0.45 * level)).toFixed(3))].map(v => +(+v).toFixed(3));
  }
  // the light over a stretch of frames, steadied: each number smoothed over about a second, gaps filled
  function lightTrack(list, n, cuts = null) {
    const has = list.map((v, f) => v ? f : -1).filter(f => f >= 0);
    if (!has.length) return null;
    const shot = list.map(() => 0);
    for (let f = 1; f < list.length; f++) shot[f] = shot[f - 1] + (cuts?.has(f) ? 1 : 0);   // (each shot's light on its own: a cut changes it at once)
    const near = f => { const same = has.filter(h => shot[h] === shot[f]), from = same.length ? same : has; return from.reduce((b, h) => Math.abs(h - f) < Math.abs(b - f) ? h : b, from[0]); };
    const filled = list.map((v, f) => v || list[near(f)]);
    return filled.slice(0, n).map((_, f) => Array.from({length: 9}, (__, c) => { let s = 0, sw = 0; for (let k = -7; k <= 7; k++) { const g = filled[f + k]; if (!g || shot[f + k] !== shot[f]) continue; const wt = 8 - Math.abs(k); s += wt * g[c]; sw += wt; } return Math.round(s / sw * 1000) / 1000; }));
  }
  const torsoOf = p => Math.max(0.02, Math.hypot((p.img[11][0] + p.img[12][0]) / 2 - hipOf(p)[0], (p.img[11][1] + p.img[12][1]) / 2 - hipOf(p)[1]));
  // the same people from frame to frame: each track's next place guessed from how it was moving, matched to the
  // nearest person by hip distance (in torso lengths) plus how little their boxes overlap, the best pairs first; a
  // track kept for 0.75 s without a match (someone hidden or crossing), then pieces of the same person joined up
  function follow(frames, fps = MOTION_FPS) {
    const keep = Math.max(2, Math.round(0.75 * fps)), N = frames.length;
    const told = frames.some(ppl => ppl.some(p => p.id !== undefined));   // (bodyPoints already told them apart: grouped as they are)
    const hip = p => [(p.img[23][0] + p.img[24][0]) / 2, (p.img[23][1] + p.img[24][1]) / 2];
    const torso = p => Math.max(0.02, Math.hypot((p.img[11][0] + p.img[12][0]) / 2 - hip(p)[0], (p.img[11][1] + p.img[12][1]) / 2 - hip(p)[1]));
    const iou = (a, b) => {
      const w = Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])), h = Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
      const u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h;
      return u > 0 ? w * h / u : 0;
    };
    const tracks = [];
    if (told) {
      const by = new Map();
      frames.forEach((ppl, f) => ppl.forEach(p => {
        let t = by.get(p.id);
        if (!t) by.set(p.id, t = {f: new Array(N).fill(null), vel: [0, 0], firstF: f, lastF: f});
        const h = hip(p);
        if (t.hip && f > t.lastF) t.vel = [0.5 * t.vel[0] + 0.5 * (h[0] - t.hip[0]) / (f - t.lastF), 0.5 * t.vel[1] + 0.5 * (h[1] - t.hip[1]) / (f - t.lastF)];
        Object.assign(t, {hip: h, box: boxOf(p.img), torso: torso(p), lastF: f}); t.f[f] = p;
      }));
      // (0.29) one track that changes clothes is two people the close look swapped (side by side, in the same top):
      // cut where its colours jump from what they've been for the last second and stay changed, and the pieces are
      // joined up again below by whose colours they carry on
      const picked = frames.picked || new Set();
      for (const [id, t] of by) if (picked.has(id)) t.pick = id;   // (0.52: someone the player clicked)
      for (const t of [...by.values()]) {
        const fs = t.f.map((p, f) => p ? f : -1).filter(f => f >= 0), cuts = [];
        let ref = null, since = 0, odd = 0;
        // (0.31) and where it jumps further in a frame than a person moves (more than a torso and a half from where it
        // was a frame before, beyond any cut in the video): the close look took someone else there
        for (let q = 1; q < fs.length; q++) {
          const a = t.f[fs[q - 1]], b = t.f[fs[q]], gap = fs[q] - fs[q - 1];
          if (gap <= 2 && !frames.cuts?.has?.(fs[q]) && Math.hypot(hip(b)[0] - hip(a)[0], hip(b)[1] - hip(a)[1]) > 1.5 * Math.max(torso(a), torso(b))) cuts.push(fs[q]);
        }
        if (t.pick === undefined) for (const f of fs) {   // (0.52: not for someone clicked: their light may change, their clothes not)
          const c = t.f[f].col;
          if (ref && c && colourGap(c, ref) > 85) { if (++odd >= 6) { cuts.push(fs[fs.indexOf(f) - 5]); ref = c; odd = 0; since = 0; } continue; }
          odd = 0; ref = blendColour(ref, c, since < 5 ? 0.5 : 0.15); since++;
        }
        cuts.sort((x, y) => x - y);
        if (!cuts.length) { tracks.push(t); continue; }
        let start = fs[0];
        for (const cut of [...cuts, N]) {
          const piece = {f: new Array(N).fill(null), vel: [0, 0], firstF: N, lastF: -1, from: t, pick: t.pick};
          for (let f = start; f < cut; f++) if (t.f[f]) { piece.f[f] = t.f[f]; piece.firstF = Math.min(piece.firstF, f); piece.lastF = f; }
          if (piece.lastF >= 0) { const p = piece.f[piece.lastF]; Object.assign(piece, {hip: hip(p), box: boxOf(p.img), torso: torso(p)}); tracks.push(piece); }
          start = cut;
        }
      }
    } else frames.forEach((ppl, f) => {
      const live = tracks.filter(t => f - t.lastF <= keep), dets = ppl.filter(p => p.img.length >= 33 && p.w.length >= 33);
      const pairs = [];
      for (const t of live) {
        const gap = f - t.lastF, guess = [t.hip[0] + t.vel[0] * gap, t.hip[1] + t.vel[1] * gap];
        for (const p of dets) {
          const h = hip(p), cost = Math.hypot(h[0] - guess[0], h[1] - guess[1]) / Math.max(t.torso, torso(p)) + (1 - iou(t.box, boxOf(p.img)));
          if (cost < 2.0) pairs.push([cost, t, p]);
        }
      }
      pairs.sort((x, y) => x[0] - y[0]);
      const usedT = new Set(), usedP = new Set();
      for (const [, t, p] of pairs) {
        if (usedT.has(t) || usedP.has(p)) continue;
        usedT.add(t); usedP.add(p);
        const h = hip(p), gap = f - t.lastF;
        t.vel = [0.5 * t.vel[0] + 0.5 * (h[0] - t.hip[0]) / gap, 0.5 * t.vel[1] + 0.5 * (h[1] - t.hip[1]) / gap];
        Object.assign(t, {hip: h, box: boxOf(p.img), torso: torso(p), lastF: f}); t.f[f] = p;
      }
      for (const p of dets) {
        if (usedP.has(p) || tracks.length >= 12) continue;
        const t = {f: new Array(N).fill(null), hip: hip(p), vel: [0, 0], box: boxOf(p.img), torso: torso(p), firstF: f, lastF: f};
        t.f[f] = p; tracks.push(t);
      }
    });
    // a piece's colours at one end, over its eight frames nearest that end (dir -1: going back from its last frame)
    const endColour = (t, from, dir) => { let c = null, n = 0; for (let f = from; f >= 0 && f < N && n < 8; f += dir) if (t.f[f]?.col) { c = blendColour(c, t.f[f].col, 1 / ++n); } return c; };
    // pieces of one person joined: a track that ends, and one that starts soon after near where it was heading
    for (let again = true; again;) {
      again = false;
      for (const a of tracks) {
        if (a.gone) continue;
        let best = null, bc = 1.5;
        for (const b of tracks) {
          if (a === b || b.gone || b.firstF <= a.lastF || b.firstF - a.lastF > 2 * fps || a.pick !== b.pick) continue;   // (0.52: never a clicked person's piece into someone else's)
          const p = b.f[b.firstF], gap = b.firstF - a.lastF, guess = [a.hip[0] + a.vel[0] * gap, a.hip[1] + a.vel[1] * gap];
          const cg = colourGap(endColour(a, a.lastF, -1), endColour(b, b.firstF, 1));   // (0.29: over each piece's nearest eight frames, not one)
          if (cg > 90) continue;   // (someone else's clothes)
          const cost = Math.hypot(hip(p)[0] - guess[0], hip(p)[1] - guess[1]) / Math.max(a.torso, torso(p)) + cg / 120;
          if (cost >= bc) continue;
          if (tracks.some(c => c !== a && c !== b && !c.gone && !(c.from && c.from === a.from) && c.f.slice(a.lastF + 1, b.firstF).some(Boolean) && c.firstF > a.lastF)) continue;   // (not if someone else took over there; 0.31: a piece of the same track, cut at a jump, doesn't count)
          bc = cost; best = b;
        }
        if (!best) continue;
        for (let f = best.firstF; f < N; f++) if (best.f[f]) a.f[f] = best.f[f];
        Object.assign(a, {hip: best.hip, vel: best.vel, box: best.box, torso: best.torso, lastF: best.lastF});
        best.gone = true; again = true;
      }
    }
    // (0.52) someone clicked: their pieces made one again, keeping in each shot the piece the click was on (or, in a
    // shot not clicked, every piece of theirs); a piece of theirs in a clicked shot without the click is someone else
    const out = [];
    if (told && frames.picked?.size) {
      const cutList = [...(frames.cuts || [])].sort((a, b) => a - b), shotOf = f => cutList.filter(c => c <= f).length;
      for (const who of [...frames.picked].sort((a, b) => a - b)) {
        const mine = tracks.filter(t => !t.gone && t.pick === who);
        if (!mine.length) continue;
        const all = new Array(N).fill(null);
        for (const t of mine) for (let f = 0; f < N; f++) if (t.f[f] && !all[f]) all[f] = t.f[f];
        // (in a shot with a click: only what runs on smoothly from each click, both ways; a jump of more than most of a
        // torso (more over a gap of a few frames), or a gap of more than half a second, ends it)
        const keepF = new Array(N).fill(false), clickedShots = new Set();
        const smooth = (a, b, gap) => Math.hypot(hip(b)[0] - hip(a)[0], hip(b)[1] - hip(a)[1]) <= 0.8 * Math.max(torso(a), torso(b)) * (1 + 0.25 * (gap - 1));
        for (const [f0, ws] of frames.pinned || []) {
          if (!ws.includes(who) || !all[f0]?.pinned) continue;
          const s = shotOf(f0); clickedShots.add(s); keepF[f0] = true;
          for (const dir of [-1, 1]) {
            let last = f0;
            for (let f = f0 + dir; f >= 0 && f < N && shotOf(f) === s && Math.abs(f - last) <= Math.max(3, Math.round(0.5 * fps)); f += dir) {
              if (!all[f]) continue;
              if (!smooth(all[last], all[f], Math.abs(f - last))) break;
              keepF[f] = true; last = f;
            }
          }
        }
        const one = {f: new Array(N).fill(null), pick: who}, rest = new Array(N).fill(null);
        let left = 0;
        for (let f = 0; f < N; f++) if (all[f]) { if (!clickedShots.has(shotOf(f)) || keepF[f]) one.f[f] = all[f]; else { rest[f] = all[f]; left++; } }
        for (const t of mine) t.gone = true;
        if (left) tracks.push({f: rest});   // (in a clicked shot, not running on from the click: someone else)
        out.push({f: one.f, seen: one.f.filter(Boolean).length / Math.max(1, N), pick: who});
      }
    }
    const others = tracks.filter(t => !t.gone && t.pick === undefined).map(t => ({f: t.f, seen: t.f.filter(Boolean).length / Math.max(1, N)})).filter(t => t.seen >= 0.15)
      .sort((x, y) => y.seen - x.seen);
    if (!out.length) return others.slice(0, MAX_PEOPLE);
    const list = new Array(MAX_PEOPLE).fill(null);   // (0.52: Person 2 picked is Person 2 here too, in their colour; the others fill the gaps)
    for (const t of out) if (t.pick < MAX_PEOPLE) list[t.pick] = t;
    for (let k = 0; k < MAX_PEOPLE && others.length; k++) if (!list[k]) list[k] = others.shift();
    return list.filter(Boolean);
  }
  // one person's points, frame by frame: gaps filled from the frame before (or the first seen), points the model
  // wasn't sure of kept from the frame before, then smoothed over three frames
  // one person's points for every frame. (0.27) Smoothed over the whole clip both ways at once (so nothing lags), each
  // point weighted by how sure the model was of it: a point it barely saw is taken mostly from the frames round it,
  // and frames where the person wasn't found are filled between the frames where they were.
  // (0.29) the points anchored to the picture. MediaPipe's 3D points are its own guess at the whole body, and they
  // shrink limbs across the picture as well as in depth (an elbow 10 cm below the shoulder in the video came back 5 cm
  // below), which the depth correction then had to make up in depth: elbows thrown forward, legs crouched. Across and
  // up-down are far truer in the picture itself, so they're taken from there, in metres by the person's torso (its 3D
  // length over the clip against its length in the picture, steadied over a second), and only the depth is the
  // model's. aspect: the video's width over its height.
  const OUT_OF_VIEW = -1;   // (a point's "seen" score when it's outside the picture: below any the model gives)
  function anchored(tr, aspect) {
    const n = tr.f.length, mid = (p, a, b, k) => (p[a][k] + p[b][k]) / 2;
    const torsoW = tr.f.filter(Boolean).map(p => Math.hypot(...[0, 1, 2].map(k => mid(p.w, 11, 12, k) - mid(p.w, 23, 24, k)))).sort((x, y) => x - y);
    if (!torsoW.length) return tr;
    const Lw = torsoW[torsoW.length >> 1];
    // (the ruler: the torso in the picture, or the shoulders' width in the torso's usual proportion to it if that's
    // longer, so someone bowing or lying, whose torso shrinks in the picture, isn't blown up to a giant)
    const shW = tr.f.filter(Boolean).map(p => Math.hypot(...[0, 1, 2].map(k => p.w[11][k] - p.w[12][k]))).sort((x, y) => x - y), ratio = Lw / Math.max(1e-4, shW[shW.length >> 1]);
    const torsoI = tr.f.map(p => p && p.img?.length >= 25 ? Math.max(Math.hypot((mid(p.img, 11, 12, 0) - mid(p.img, 23, 24, 0)) * aspect, mid(p.img, 11, 12, 1) - mid(p.img, 23, 24, 1)),
      ratio * Math.hypot((p.img[11][0] - p.img[12][0]) * aspect, p.img[11][1] - p.img[12][1])) : null);
    const R = 7, root = new Array(n).fill(null), medI = torsoI.filter(Boolean).sort((x, y) => x - y)[torsoI.filter(Boolean).length >> 1] || 0;
    const res = {...tr, root, f: tr.f.map((p, f) => {
      if (!p || !torsoI[f] || p.img.length < 33) return p;
      // (0.31) a body collapsed in the picture (less than half its usual size from one frame to the next: the model
      // lost them, as from behind in a close-up) is dropped, and filled from the frames round it
      const nb = [torsoI[f - 1], torsoI[f + 1]].filter(Boolean);
      if (torsoI[f] < 0.5 * medI && nb.length && nb.every(x => x > 1.5 * torsoI[f])) return null;
      const near = []; for (let k = -R; k <= R; k++) if (torsoI[f + k]) near.push(torsoI[f + k]);
      near.sort((x, y) => x - y);
      const sc = Lw / Math.max(1e-4, near[near.length >> 1]), hx = mid(p.img, 23, 24, 0), hy = mid(p.img, 23, 24, 1);
      // (0.31) where they are, from the camera: across (the hips' place in the picture, in metres at their distance)
      // and how far away (the bigger they look, the nearer: a camera seeing about 55 degrees up and down, which most
      // phones and cameras do, puts someone whose torso fills a fifth of the picture about 2.5 m away)
      root[f] = [(hx - 0.5) * aspect * sc, sc / 1.04];
      // (well outside the picture: a guess. Just past the edge, as feet tucked under someone sitting at the bottom of
      // the frame, the model's guess is usually sound, so that still counts as seen.)
      // (0.86: tr.view, a music video's picture inside any black bars; a fifth of that past its edge)
      const [vx0, vy0, vx1, vy1] = tr.view || [0, 0, 1, 1], mx = 0.2 * (vx1 - vx0), my = 0.2 * (vy1 - vy0);
      const inside = i => p.img[i][0] > vx0 - mx && p.img[i][0] < vx1 + mx && p.img[i][1] > vy0 - my && p.img[i][1] < vy1 + my;   // (a fifth of the picture past its edge)
      // (0.86, a music video's: knees and feet the model is unsure of, under 0.7, count as out of view too. In a
      // waist-up close-up it lays a small whole body over the top half it sees, hips at the chest and knees beside
      // them, and scores those knees 0.04 to 0.67, where legs in view mostly score over 0.9; on Vroom Vroom 5.9% of
      // knees in view scored under 0.7, and a dip of a frame or two is made up by the frames round it, as each point
      // takes the surest score within three frames). Past the edge of the picture (in a black bar or the fifth beyond
      // it) the model is only guessing, so there they must score 0.9: in that close-up one frame's knee below the bar
      // scored 0.69, was taken as seen for the frames round it, and turned the thigh up for the whole shot.
      const inPicture = i => p.img[i][0] >= vx0 && p.img[i][0] <= vx1 && p.img[i][1] >= vy0 && p.img[i][1] <= vy1;
      const unsure = (v, i) => tr.view && i >= 25 && (v[3] < 0.7 || (v[3] < 0.9 && !inPicture(i)));
      return {...p, w: p.w.map((v, i) => [(p.img[i][0] - hx) * aspect * sc, (p.img[i][1] - hy) * sc, v[2], inside(i) && !unsure(v, i) ? v[3] : OUT_OF_VIEW])};
    })};
    return res;
  }
  function cleanTrack(tr) {
    const cuts = tr.cuts, still = tr.stillCamera;
    if (CAPTURE.anchor && tr.aspect && !tr.metric) tr = anchored(tr, tr.aspect);   // (0.32: the capture helper's points are a body fit already, in metres)
    const n = tr.f.length, seen = despike(tr.f.map(p => p ? p.w : null), cuts), firstSeen = seen.findIndex(Boolean);
    // (0.29) each shot between cuts on its own: nothing is smoothed or filled across a cut
    const shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (cuts?.has(f) ? 1 : 0);
    if (firstSeen < 0) return [];
    const npts = seen[firstSeen].length, out = new Array(n);
    if (!CAPTURE.smooth) {   // (as before 0.27: the last sure point held, a light 1-2-1 blur)
      let last = null;
      for (let f = 0; f < n; f++) { const p = tr.f[f]; if (p) last = p.w.map((v, i) => (v[3] < 0.3 && last ? last[i] : v)); out[f] = last; }
      for (let f = 0; f < n && !out[f]; f++) out[f] = seen[firstSeen];
      return out.map((pts, f) => pts.map((v, i) => [0, 1, 2].map(c => 0.25 * out[Math.max(0, f - 1)][i][c] + 0.5 * v[c] + 0.25 * out[Math.min(n - 1, f + 1)][i][c])));
    }
    const SIG = 1.1, R = 3, kern = Array.from({length: 2 * R + 1}, (_, k) => Math.exp(-((k - R) ** 2) / (2 * SIG * SIG)));
    for (let f = 0; f < n; f++) {
      out[f] = [];
      for (let i = 0; i < npts; i++) {
        let sw = 0, acc = [0, 0, 0], vis = -Infinity;   // (0.29: from below, so a point out of view everywhere round it stays OUT_OF_VIEW)
        for (let k = -R; k <= R; k++) {
          const g = seen[f + k]; if (!g || shot[f + k] !== shot[f]) continue;
          const v = g[i], w = kern[k + R] * Math.max(0.02, Math.min(1, v[3])) ** 2;   // (sure points count far more)
          acc = [acc[0] + w * v[0], acc[1] + w * v[1], acc[2] + w * v[2]]; sw += w; vis = Math.max(vis, v[3]);
        }
        out[f].push(sw > 0 ? [acc[0] / sw, acc[1] / sw, acc[2] / sw, vis] : null);
      }
    }
    // (frames with no one near: filled between the nearest frames that have the point, straight across)
    for (let i = 0; i < npts; i++) {
      const has = [];
      for (let f = 0; f < n; f++) if (out[f][i]) has.push(f);
      if (!has.length) { for (let f = 0; f < n; f++) out[f][i] = [0, 0, 0, 0]; continue; }
      for (let f = 0; f < n; f++) {
        if (out[f][i]) continue;
        const hs = has.filter(h => shot[h] === shot[f]), H2 = hs.length ? hs : has;   // (0.29: filled from its own shot where it can be)
        const b = H2.findIndex(h => h > f), hi = b < 0 ? H2[H2.length - 1] : H2[b], lo = b <= 0 ? (b < 0 ? hi : H2[0]) : H2[b - 1];
        const w = hi === lo ? 0 : (f - lo) / (hi - lo), A = out[lo][i], B = out[hi][i];
        out[f][i] = [0, 1, 2].map(c => A[c] + (B[c] - A[c]) * Math.max(0, Math.min(1, w))).concat([Math.min(A[3], B[3])]);   // (0.29: as sure as the frames it's filled between)
      }
    }
    // (0.58) lost for good in a shot (no frame of theirs after, or before): after half a second their arms and legs count
    // as out of view, so the Sim eases back to a relaxed stance (motionFrom's limbs-out-of-view easing) instead of
    // holding the last pose the model guessed, which was often a collapsed one (the Lindy hop clip lay back for 8 s)
    const seenAt = new Array(n).fill(false);
    for (let f = 0; f < n; f++) seenAt[f] = !!seen[f];
    const HOLD = 8;   // (frames: about half a second)
    for (let f = 0; f < n && CAPTURE.ease; f++) {
      if (seenAt[f]) continue;
      let a = f - 1, b = f + 1;
      while (a >= 0 && !seenAt[a] && shot[a] === shot[f]) a--;
      while (b < n && !seenAt[b] && shot[b] === shot[f]) b++;
      const before = a >= 0 && seenAt[a] && shot[a] === shot[f], after = b < n && seenAt[b] && shot[b] === shot[f];
      if (before && after) continue;   // (a gap with them on both sides: filled straight between, as before)
      if (Math.min(before ? f - a : Infinity, after ? b - f : Infinity) <= HOLD) continue;
      for (let i = 13; i < Math.min(npts, 33); i++) if (i <= 22 || i >= 25) out[f][i] = [...out[f][i].slice(0, 3), OUT_OF_VIEW];
    }
    const res = out.map(pts => pts.map(v => v.slice(0, 3).concat([v[3]])));
    res.cuts = cuts;   // (for motionFrom: the turn and travel carry on across a cut rather than jumping with the camera)
    if (tr.fresh) res.fresh = true;   // (0.86, a music video's: limbs out of view start each shot from standing)
    // (0.31) the path across the floor from the picture, when the camera stood still: smoothed over about a second
    // (within each shot), gaps filled, and each new shot carrying on from where the last one ended
    // (0.55) with a camera that moved, their place across the picture too: a camera that follows a dancer keeps them
    // where they are in the picture, so the Sim stays where they are too, rather than wandering off with the planted
    // feet's small slips added up. How far away isn't taken from it (a zoom looks the same as coming nearer): that's
    // left to the planted feet
    if (typeof still === "boolean" && tr.root?.some(Boolean)) {
      const rt = tr.root, has = rt.map((v, f) => v ? f : -1).filter(f => f >= 0), path = new Array(n);
      for (let f = 0; f < n; f++) {
        if (rt[f]) { path[f] = rt[f]; continue; }
        const b = has.findIndex(h => h > f), hi = b < 0 ? has.at(-1) : has[b], lo = b <= 0 ? (b < 0 ? hi : has[0]) : has[b - 1];
        const w = hi === lo ? 0 : (f - lo) / (hi - lo); path[f] = [0, 1].map(c => rt[lo][c] + (rt[hi][c] - rt[lo][c]) * w);
      }
      const sm = path.map((_, f) => { let a = [0, 0], sw = 0; for (let k = -7; k <= 7; k++) { const g = f + k; if (g < 0 || g >= n || shot[g] !== shot[f]) continue; const w = 8 - Math.abs(k); a = [a[0] + w * path[g][0], a[1] + w * path[g][1]]; sw += w; } return [a[0] / sw, a[1] / sw]; });
      let off = [0, 0];
      res.root = sm.map((v, f) => { if (f && shot[f] !== shot[f - 1]) off = [off[0] + sm[f - 1][0] - v[0], off[1] + sm[f - 1][1] - v[1]]; return [v[0] + off[0], v[1] + off[1]]; });
      res.root.across = still === false;   // (only across the picture: how far away is left to the planted feet)
    }
    return res;
  }
  // (0.31) a point that jumps for a frame or two and comes back (the model's slip, or a glance at someone else) is
  // put back where the frames round it have it: each point's distance from the middle of the seven frames round it,
  // against how much it usually moves there (a Hampel filter); only jumps of 8 cm or more count
  function despike(seen, cuts = null) {
    const n = seen.length, out = seen.map(p => p && p.map(v => v.slice())), shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (cuts?.has(f) ? 1 : 0);
    const np = seen.find(Boolean)?.length || 0;
    for (let i = 0; i < np; i++) for (let f = 0; f < n; f++) {
      if (!seen[f]) continue;
      const nb = []; for (let k = -3; k <= 3; k++) if (k && seen[f + k] && shot[f + k] === shot[f]) nb.push(seen[f + k][i]);
      if (nb.length < 4) continue;
      const medOf = c => nb.map(v => v[c]).sort((x, y) => x - y)[nb.length >> 1], md = [0, 1, 2].map(medOf);
      const dists = nb.map(v => Math.hypot(v[0] - md[0], v[1] - md[1], v[2] - md[2])).sort((x, y) => x - y), mad = dists[dists.length >> 1];
      const me = seen[f][i], d = Math.hypot(me[0] - md[0], me[1] - md[1], me[2] - md[2]);
      if (d > Math.max(0.08, 3.5 * mad)) out[f][i] = [md[0], md[1], md[2], Math.min(me[3], 0.3)];
    }
    return out;
  }
  // a Sim's copied movement from one person's points: each frame's turns of the main bones (whole numbers, x 10,000),
  // how far the hips rise or drop (mm) and how far the body has turned since the start (milliradians)
  // (0.30) "Move like a Sims 2 animation": the upper body goes pose to pose (M.keyPoses, M.easeBetween), each move a
  // little bigger (12%, within the joint limits after). The legs and hips are left as copied, so planted feet stay put.
  // (0.72) Eased as the game's own moves are (M.gameEase), the biggest quarter carried 12.5% past and back.
  const STYLE_BONES = ["spine0", "spine1", "spine2", "neck", "head", "l_clavicle", "r_clavicle", "l_upperarm", "r_upperarm", "l_forearm", "r_forearm", "l_hand", "r_hand"];
  // (0.87) with the song's beats (frames), each pose comes to rest on the nearest beat or half beat, as a dance's do
  // (within a third of a beat, so in practice every pose between the first beat and the last; two in the same half
  // beat become one); a pose outside the song's beats stays where the person paused
  function onBeat(keys, beats, n) {
    if (!beats?.length || beats.length < 2) return keys;
    const marks = [];
    beats.forEach((b, j) => { marks.push(b); if (j + 1 < beats.length) marks.push(Math.round((b + beats[j + 1]) / 2)); });
    const gap = (beats[beats.length - 1] - beats[0]) / (beats.length - 1), reach = Math.max(1, Math.round(gap / 3));
    const out = keys.map((k, j) => {
      if (j === 0 || j === keys.length - 1) return k;
      let best = k, d = reach + 1;
      for (const m of marks) if (Math.abs(m - k) < d) { d = Math.abs(m - k); best = m; }
      return d <= reach ? Math.max(1, Math.min(n - 2, best)) : k;
    });
    return [...new Set(out)].sort((x, y) => x - y);
  }
  function gameStyle(P, base, cuts = null, beats = null) {
    const ids = STYLE_BONES.map(n => base.at[n]).filter(i => i !== undefined);
    if (P.length < 4 || !ids.length) return null;
    const ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));
    const raw = P.map((p, f) => f ? ids.reduce((s2, i) => s2 + ang(p.sk.q[i], P[f - 1].sk.q[i]), 0) : 0);
    raw[0] = raw[1] ?? 0;
    const speed = raw.map((_, f) => (raw[Math.max(0, f - 1)] + 2 * raw[f] + raw[Math.min(raw.length - 1, f + 1)]) / 4);
    const keys = [...new Set([...onBeat(M.keyPoses(speed), beats, P.length), ...[...(cuts || [])].flatMap(c => [c - 1, c]).filter(f => f > 0 && f < P.length)])].sort((x, y) => x - y);   // (a cut: the shots aren't eased into each other)
    // (1.06, CAPTURE.pace 0.5, the owner's choice: each move made in half its time, held at the pose before, so moves
    // come and go as briskly as the game's and the body is still about as often; 1, as before)
    for (const i of ids) {   // (0.72: the game's own ease, and a quarter of the big moves carried a little past, as the game's are)
      const seq = P.map(p => p.sk.q[i]), eased = M.easeBetween(seq, keys, M.gameEase, M.overshootMoves(seq, keys), CAPTURE.pace);
      P.forEach((p, f) => { p.sk.q[i] = M.exaggerate(eased[f], base.q[i], 1.12); });
    }
    return keys;
  }
  // (0.91) "Move like a Sims 2 animation" in the game's own moves, not only its timing: each move of the copy (key
  // pose to key pose, so beat to beat where the song has one) matched to the nearest stretch of the same length in
  // any of the game's dances (dance_library: the Dances menu, upper body only), and the Sim blended towards it, so the
  // dancer's rhythm and direction stay but the moves are the game's own. As motion matching does it: four moments of
  // each move compared bone by bone (1 - dot squared, arms weighted most), carrying on in the same dance from where
  // the last move ended costs nothing and changing dance costs MATCH.change, so moves flow as the game plays a dance
  // through. Where one dance gives way to another the two are faded across linearly over the game's own 233 ms
  // (anim_blend_dance_sit.md: a fixed 7-frame fade, centred on the switch). A move nothing in the game is near (the
  // dancer's own) is blended less: fully from MATCH.good, not at all past MATCH.poor. Legs and hips stay as copied.
  // P: the frames (changed in place); before: each frame's copied turns of lib.bones, before gameStyle's easing.
  // Gives {moves, near (median distance), blend (mean), dances: how many different, top: [[label, moves]...]} or null.
  const MATCH = {mix: 0.6, hands: 0.3, change: 0.01, good: 0.03, poor: 0.12, stretch: [0.8, 1, 1.25], pair: 0.02, near: 2.8};   // (0.95: stretch, a game move played this much faster or slower to fit the dancer's timing; 1.05: near 2.5 to 2.8, so Hiplet's front pair counts as a couple)
  const MATCH_W = {l_upperarm: 2, r_upperarm: 2, l_forearm: 2, r_forearm: 2, l_clavicle: 1, r_clavicle: 1, l_hand: 0.5, r_hand: 0.5, neck: 0.5, head: 0.5};
  function danceLibFrom(r) {
    if (!r?.clips?.length || !Array.isArray(r.bones) || r.fps !== MOTION_FPS) return null;
    const f32 = s => { const u = Uint8Array.from(atob(s), c => c.charCodeAt(0)); return new Float32Array(u.buffer); };
    const clips = r.clips.map(c => ({key: c.key, label: c.label, group: c.group, n: c.frames, q: f32(c.q)})).filter(c => c.n >= 2 && c.q.length === c.n * r.bones.length * 4);
    return clips.length ? {bones: r.bones.slice(), clips} : null;
  }
  const danceLibs = new Map();   // (per Sim and age: a promise of danceLibFrom's library or null)
  function danceLib(a) {
    if (!a?.sim?.guid || !a.rec) return Promise.resolve(null);
    const k = moveKey(a);
    // (1.05: nothing read, or nothing to read yet, isn't kept either: the next copy asks again)
    if (!danceLibs.has(k)) danceLibs.set(k, api(moveQuery(a, "dances=1")).then(danceLibFrom).then(lib => { if (!lib) danceLibs.delete(k); return lib; }, () => { danceLibs.delete(k); return null; }));
    return danceLibs.get(k);
  }
  // (0.95) every dance mirrored too (left and right swapped, as the pose tools mirror: each bone's change from where
  // it rests, reflected across the Sim's middle), so a dancer leading with their left can match a move the game
  // leads with the right. Worked out once per library, on the Sim's own resting skeleton.
  function withMirrors(lib, base) {
    if (lib.all) return lib.all;
    if (!base.parent || !base.q) return lib.clips;
    const nb = lib.bones.length, W = M.world(base), ids = lib.bones.map(n => base.at[n]);
    const other = lib.bones.map(n => { const m = /^([lr])_(.+)$/.exec(n), o = m ? (m[1] === "l" ? "r_" : "l_") + m[2] : n; return lib.bones.indexOf(o); });
    if (other.some(k => k < 0)) return (lib.all = lib.clips);
    const par = i => { const p = base.parent[i]; return p < 0 ? [0, 0, 0, 1] : W[p].q; };
    const mirrored = lib.clips.map(c => {
      const q = new Float32Array(c.q.length);
      for (let f = 0; f < c.n; f++) for (let bi = 0; bi < nb; bi++) {
        const o = (f * nb + bi) * 4, i = ids[bi], j = ids[other[bi]], Pi = par(i), Pj = par(j);
        const C = M.qmul(M.qmul(Pi, M.qmul([c.q[o], c.q[o + 1], c.q[o + 2], c.q[o + 3]], M.conj(base.q[i]))), M.conj(Pi));
        const r = M.qmul(M.qmul(M.qmul(M.conj(Pj), [C[0], -C[1], -C[2], C[3]]), Pj), base.q[j]), l = Math.hypot(...r) || 1;
        q.set(r.map(x => x / l), (f * nb + other[bi]) * 4);
      }
      return {...c, key: c.key + "|m", label: c.label + ", mirrored", q};
    });
    return (lib.all = [...lib.clips, ...mirrored]);
  }
  // the clips a Sim's moves are matched against: the library, mirrored too, partner dances as CAPTURE says
  function clipsFor(lib0, base) {
    const own = CAPTURE.mirrorMoves ? withMirrors(lib0, base) : lib0.clips;
    return CAPTURE.partnerMoves ? own : own.filter(c => c.group !== "Partner dances");
  }
  // how far a copied move (frames a + js of before) is from a clip's stretch starting at frame s, played r times as fast
  function moveDist(before, a, js, Q, F, s, r, w, nb, sw) {
    let d = 0;
    for (const j of js) {
      const src = before[a + j], o = (Math.round(s + j * r) % F) * nb * 4;
      for (let bi = 0; bi < nb; bi++) { const q = src[bi], p = o + bi * 4, dt = q[0] * Q[p] + q[1] * Q[p + 1] + q[2] * Q[p + 2] + q[3] * Q[p + 3]; d += w[bi] * (1 - dt * dt); }
    }
    return d / (sw * js.length);
  }
  const sampleAt = n => n <= 4 ? [...Array(n).keys()] : [0, 1, 2, 3].map(t => Math.round(t * (n - 1) / 3));   // (four moments of a move)
  // plan (1.00): a couple's moves chosen together (pairMoves), {keys, segs: [{c, s, r} or null for each move]}: those
  // moves are this half of the game's partner dance, the others matched on their own as before
  function gameMoves(P, base, keys, lib0, before, cuts = null, plan = null) {
    const lib = {...lib0, clips: clipsFor(lib0, base)};
    if (plan) keys = plan.keys;
    const nb = lib.bones.length, ids = lib.bones.map(n => base.at[n]);
    if (ids.some(i => i === undefined) || keys.length < 2 || before.some(r => r.some(q => !q))) return null;
    const w = lib.bones.map(n => MATCH_W[n] ?? 1), sw = w.reduce((s, x) => s + x, 0), cut = new Set(cuts || []);
    const segs = [];
    let prev = null;
    for (let k = 0; k + 1 < keys.length; k++) {
      const a = keys[k], b = keys[k + 1], n = b - a + 1;
      if (b - a === 1 && cut.has(b)) { segs.push({a, b, skip: true}); prev = null; continue; }   // (across a cut: nothing to match)
      const js = sampleAt(n), set = plan?.segs[k];
      let best = null;
      if (set && lib.clips[set.c]) { const c = lib.clips[set.c]; best = {c: set.c, s: set.s, r: set.r, d: moveDist(before, a, js, c.q, c.n, set.s, set.r, w, nb, sw), pair: true}; }
      else lib.clips.forEach((c, ci) => {
        const F = c.n, Q = c.q;
        for (const r of MATCH.stretch) for (let s = 0; s < F; s++) {   // (the game's dances loop: a stretch may run on past the end into the start)
          const d = moveDist(before, a, js, Q, F, s, r, w, nb, sw);
          const cost = d + (prev && prev.c === ci && prev.end === s ? 0 : MATCH.change);
          if (!best || cost < best.cost) best = {c: ci, s, r, d, cost};
        }
      });
      if (!best) { segs.push({a, b, skip: true}); prev = null; continue; }   // (no clips to match: partner dances only, and those off)
      best.a = a; best.b = b; best.end = Math.round(best.s + (n - 1) * best.r) % lib.clips[best.c].n;
      best.conf = Math.max(0, Math.min(1, (MATCH.poor - best.d) / (MATCH.poor - MATCH.good)));
      segs.push(best); prev = best;
    }
    // each frame's target: the matched stretches, each switch faded as the game fades one clip into the next (Part 2:
    // M.fadeMs, 233 ms or half the shorter move, a straight-line weight centred on the switch, each bone turned along
    // the shortest way): at 15 frames a second the frames either side of a switch get 21%, 50% and 79% of the next
    // move. (Before 1.05: a weighted sum over 4 frames, from 12.5% to 87.5%.)
    const dt = 1000 / MOTION_FPS, tgt = P.map(() => null);
    const fadeAt = k => (k <= 0 || k >= segs.length || segs[k - 1].skip || segs[k].skip) ? 0 : Math.min(M.fadeMs((segs[k - 1].b - segs[k - 1].a) * dt), M.fadeMs((segs[k].b - segs[k].a) * dt));
    segs.forEach((sg, k) => {
      if (sg.skip) return;
      const c = lib.clips[sg.c], F = c.n, Fa = fadeAt(k), Fb = fadeAt(k + 1);
      for (let f = Math.max(0, sg.a - Math.ceil(Fa / 2 / dt)); f <= Math.min(P.length - 1, sg.b + Math.ceil(Fb / 2 / dt)); f++) {
        const up = Fa ? Math.min(1, 0.5 + (f - sg.a) * dt / Fa) : (f >= sg.a ? 1 : 0), down = Fb ? Math.min(1, 0.5 - (f - sg.b) * dt / Fb) : (f <= sg.b ? 1 : 0), fade = Math.max(0, Math.min(up, down));
        if (fade <= 0) continue;
        const o = ((((Math.round(sg.s + (f - sg.a) * sg.r)) % F) + F) % F) * nb * 4, t = tgt[f] ||= [];
        t.push({fade, conf: sg.conf, q: lib.bones.map((_, bi) => { const p = o + bi * 4; return [c.q[p], c.q[p + 1], c.q[p + 2], c.q[p + 3]]; })});
      }
    });
    let blend = 0;
    tgt.forEach((t, f) => {
      if (!t?.length) return;
      // (on a switch both moves are here, their weights adding to 1; elsewhere one, whole)
      const tot = t.reduce((s, x) => s + x.fade, 0);
      if (tot <= 0) return;
      const m = MATCH.mix * t.reduce((s, x) => s + x.fade * x.conf, 0) / tot;
      blend += m;
      lib.bones.forEach((n, bi) => {
        let q = t[0].q[bi];
        if (t.length > 1) q = M.slerp(q, t[1].q[bi], t[1].fade / tot);
        const i = ids[bi], l = Math.hypot(...q);
        if (l < 1e-6) return;
        P[f].sk.q[i] = M.slerp(P[f].sk.q[i], q.map(x => x / l), /^[lr]_hand$/.test(n) ? m * MATCH.hands / MATCH.mix : m);
      });
    });
    const used = segs.filter(s => !s.skip), count = new Map();
    for (const s of used) count.set(lib.clips[s.c].label, (count.get(lib.clips[s.c].label) || 0) + 1);
    const ds = used.map(s => s.d).sort((x, y) => x - y);
    return {moves: used.length, near: ds.length ? +ds[ds.length >> 1].toFixed(4) : null, blend: +(blend / P.length).toFixed(3),
            dances: count.size, top: [...count].sort((x, y) => y[1] - x[1]).slice(0, 5), mirrored: used.filter(s => lib.clips[s.c].key.endsWith("|m")).length,
            partner: used.filter(s => lib.clips[s.c].group === "Partner dances").length, stretched: used.filter(s => s.r !== 1).length, paired: used.filter(s => s.pair).length};
  }
  // (1.00) two people dancing together, matched as a couple: each move (from both people's key poses) compared with
  // the two halves of each of the game's partner dances at the same moment (couples rave, slow dance, close dance,
  // either person as either half, the couple mirrored too), carrying on in the same dance costing nothing. A move is
  // danced as the couple's where that fits them both nearly as well as each person's own best match does (on
  // average within MATCH.pair), so the two stay in step in one game dance; other moves are matched one by one.
  // A, B: motionFrom's matching inputs (motion.pairing: lib, base, before, keys), the same frames. Gives
  // {keys, a: plan segs for A, b: for B, used: moves danced together, of, top: [[label, moves]...]} or null.
  function pairMoves(A, B, cuts = null) {
    if (!A || !B || A.before.length !== B.before.length || A.lib.bones.join() !== B.lib.bones.join()) return null;
    const ca = clipsFor(A.lib, A.base), cb = clipsFor(B.lib, B.base), nb = A.lib.bones.length;
    const half = new Map(cb.map((c, i) => [c.key, i])), other = k => k.replace(/-sim([ab])-/i, (m0, x) => m0.slice(0, 4) + ({a: "b", b: "a", A: "B", B: "A"})[x] + "-");
    const duos = [];
    ca.forEach((c, i) => { if (c.group !== "Partner dances") return; const j = half.get(other(c.key)); if (j !== undefined && j !== i && cb[j].n === c.n && other(c.key) !== c.key) duos.push([i, j]); });
    if (!duos.length) return null;
    const cut = new Set(cuts || []), w = A.lib.bones.map(n => MATCH_W[n] ?? 1), sw = w.reduce((s, x) => s + x, 0);
    const all = [...new Set([...A.keys, ...B.keys])].sort((x, y) => x - y);
    // (keys at least 3 frames from the last one kept, so two people's interleaved key poses don't thin each other out;
    // the last, and both sides of a cut, always kept)
    const keys = [];
    all.forEach((k, i) => { if (!keys.length || i === all.length - 1 || cut.has(k) || cut.has(k + 1) || k - keys.at(-1) >= 3) keys.push(k); });
    if (keys.length > 2 && keys.at(-1) - keys.at(-2) < 3 && !cut.has(keys.at(-2)) && !cut.has(keys.at(-2) + 1)) keys.splice(-2, 1);
    // (each person's own best for a move, kept with their matching inputs: a person close to two others is judged once)
    const ownBest = (X, clips, a, js, n) => {
      const memo = X.own ||= new Map(), key = `${a}+${n}`;
      if (memo.has(key)) return memo.get(key);
      let m = Infinity;
      for (const c of clips) for (const r of MATCH.stretch) for (let s = 0; s < c.n; s++) m = Math.min(m, moveDist(X.before, a, js, c.q, c.n, s, r, w, nb, sw));
      memo.set(key, m);
      return m;
    };
    const pa = [], pb = [], count = new Map();
    let prev = null, used = 0, of = 0;
    for (let k = 0; k + 1 < keys.length; k++) {
      const a = keys[k], b = keys[k + 1], n = b - a + 1;
      if (b - a === 1 && cut.has(b)) { pa.push(null); pb.push(null); prev = null; continue; }
      const js = sampleAt(n);
      let best = null;
      duos.forEach(([i, j], di) => {
        const F = ca[i].n;
        for (const r of MATCH.stretch) for (let s = 0; s < F; s++) {
          const d = (moveDist(A.before, a, js, ca[i].q, F, s, r, w, nb, sw) + moveDist(B.before, a, js, cb[j].q, F, s, r, w, nb, sw)) / 2;
          const cost = d + (prev && prev.di === di && prev.end === s ? 0 : MATCH.change);
          if (!best || cost < best.cost) best = {di, i, j, s, r, d, cost};
        }
      });
      of++;
      const alone = (ownBest(A, ca, a, js, n) + ownBest(B, cb, a, js, n)) / 2;
      if (best.d <= alone + MATCH.pair && best.d < MATCH.poor) {
        best.end = Math.round(best.s + (n - 1) * best.r) % ca[best.i].n; prev = best; used++;
        pa.push({c: best.i, s: best.s, r: best.r}); pb.push({c: best.j, s: best.s, r: best.r});
        const l = ca[best.i].label.replace(/ \([AB]\)/, ""); count.set(l, (count.get(l) || 0) + 1);
      } else { pa.push(null); pb.push(null); prev = null; }
    }
    return {keys, a: pa, b: pb, used, of, top: [...count].sort((x, y) => y[1] - x[1]).slice(0, 3)};
  }
  // (1.00) whether two followed people dance together: their hips within MATCH.near torso lengths (median) over the
  // frames where both are seen, and both seen in at least a third of the frames
  function closeTogether(A, B) {
    const d = apartOf(A, B);
    return d !== null && d <= MATCH.near;
  }
  // (median hip distance in torso lengths, or null when they're seen together in under a third of the frames)
  function apartOf(A, B) {
    const asp = A.aspect || 1, n = Math.min(A.f.length, B.f.length), ds = [];
    for (let f = 0; f < n; f++) {
      const p = A.f[f], q = B.f[f];
      if (!p?.img || !q?.img) continue;
      const hp = hipOf(p), hq = hipOf(q);
      ds.push(Math.hypot((hp[0] - hq[0]) * asp, hp[1] - hq[1]) / ((torsoOf(p) + torsoOf(q)) / 2));
    }
    if (!n || ds.length < n / 3) return null;
    return ds.sort((x, y) => x - y)[ds.length >> 1];
  }
  // (1.00) everyone copied at once (the music video maker's part, Scene's copy of several people): each made on their
  // own, then each couple dancing close together (closeTogether) with moves the game's partner dances fit (pairMoves)
  // made again with those moves, the couple with the most moves together first. list: [{pts, track, make(pts)}].
  // The page is let go between each piece of work (so it doesn't freeze with several people), and job.off (the Stop
  // button) ends it early: then what's made so far is given back and the caller stops.
  async function copyTogether(list, job = null) {
    const breath = () => new Promise(r => setTimeout(r, 0)), ms = [];
    for (const x of list) { ms.push(x.make(x.pts)); await breath(); if (job?.off) return ms; }
    if (!CAPTURE.match || !CAPTURE.partnerMoves || !CAPTURE.pairs || list.length < 2) return ms;
    const found = [];
    for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
      if (!ms[i]?.pairing || !ms[j]?.pairing || !list[i].track || !list[j].track || !closeTogether(list[i].track, list[j].track)) continue;
      const plan = pairMoves(ms[i].pairing, ms[j].pairing, list[i].pts.cuts);
      if (plan?.used) found.push({i, j, plan});
      await breath(); if (job?.off) return ms;
    }
    const taken = new Set();
    for (const {i, j, plan} of found.sort((x, y) => y.plan.used - x.plan.used)) {
      if (taken.has(i) || taken.has(j)) continue;
      taken.add(i); taken.add(j);
      for (const [k, segs, w] of [[i, plan.a, j], [j, plan.b, i]]) {
        const m = list[k].make(Object.assign(list[k].pts.slice(), list[k].pts, {pairPlan: {keys: plan.keys, segs}}));   // (the points are a list with fields: kept a list)
        if (m.report?.matched) m.report.matched.pair = {with: w, moves: plan.used, of: plan.of, top: plan.top};
        ms[k] = m;
        await breath(); if (job?.off) return ms;
      }
    }
    return ms;
  }
  // the hands as the game shapes them, the nearest to the person's, a new shape only once it's been nearer for three
  // frames (no flicker), then eased over 3 frames
  // (0.71) from the game's own hand library (the anthropometry session's survey of 6,019 clips, hand_poses.json: the
  // most used exact pose of each kind, right hand, degrees in F3D_HAND_SHAPES' layout: thumb [base swing, joint, tip],
  // the others [knuckle, finger]). The game has no thumbs up or peace sign, so the Sims style doesn't either; the
  // tracker's own hand menu (F3D_HAND_SHAPES) is unchanged.
  const GAME_HANDS = {open: {thumb: [0, 0, 0], index: [0, 0], mid: [0, 0], pinky: [0, 0]},
    slight: {thumb: [8, -6, -32], index: [4, 7], mid: [5, 13], pinky: [10, 13]},
    relaxed: {thumb: [24, -5, 0], index: [14, 32], mid: [29, 43], pinky: [40, 59]},
    grip: {thumb: [9, -4, -30], index: [14, 77], mid: [29, 77], pinky: [40, 77]},
    fist: {thumb: [44, -20, -83], index: [74, 98], mid: [86, 98], pinky: [86, 100]},
    point: {thumb: [13, 0, -10], index: [0, 0], mid: [77, 100], pinky: [100, 87]}};
  function gameHands(detail) {
    const names = Object.keys(GAME_HANDS), flat = h => [...h.thumb, ...h.index, ...h.mid, ...h.pinky];
    const shapes = names.map(k => flat(GAME_HANDS[k]));
    const out = detail.map(r => r && {...r});
    for (const sd of ["l", "r"]) {
      // (0.90) as the game's dances change hands (the anthropometry session's anim_dance_hands.json, 239 dance clips):
      // about 0.24 changes a second a hand, so a shape is held at least HAND_HOLD seconds; each change ramps over 167 ms
      // (5 frames at 30 a second, the median) on a Hermite with end slopes 0.4 (finger_ramp_10dec: progress 0.06, 0.14,
      // ... 0.94), not snapped
      let cur = -1, want = -1, run = 0, since = 0;
      const hold = Math.round(HAND_HOLD * MOTION_FPS);
      const pick = detail.map(r => {
        since++;
        if (!r?.[sd]) return cur;
        const v = flat(r[sd]), d = shapes.map(sh => sh.reduce((s2, x, k) => s2 + Math.abs(x - v[k]), 0)), best = d.indexOf(Math.min(...d));
        if (cur < 0) { cur = best; since = 0; }
        else if (best !== cur) { if (best === want) run++; else { want = best; run = 1; } if (run >= 3 && since >= hold) { cur = best; run = 0; since = 0; } }
        else run = 0;
        return cur;
      });
      const R = Math.max(2, Math.round(0.167 * MOTION_FPS)), ramp = s => { const k = 0.4; return s * s * (3 - 2 * s) + k * (s * s * s - 2 * s * s + s) + k * (s * s * s - s * s); };
      const vals = pick.map(k => k >= 0 ? shapes[k] : null);
      vals.forEach((v, f) => {
        if (!v || !out[f]) return;
        let sm = v;
        for (let j = 0; j < R; j++) {   // (a change at f - j, from the shape before it: this frame is j + 0.5 steps into the ramp)
          const c = f - j, a = vals[c - 1];
          if (c < 1 || !a || pick[c] === pick[c - 1]) continue;
          const t = ramp((j + 0.5) / R);
          sm = v.map((x, k) => a[k] + (x - a[k]) * t);
          break;
        }
        out[f][sd] = {thumb: sm.slice(0, 3), index: sm.slice(3, 5), mid: sm.slice(5, 7), pinky: sm.slice(7, 9)};
      });
    }
    return out;
  }
  // (0.87) the hands as the person's, but always a hand a Sim could make: each frame's reading laid on the game's own
  // hand shapes (GAME_HANDS), as a mix of the nearest ones (weights falling off with distance, so the nearest
  // dominates), the weights eased over about 0.2 s. A mix of real hand shapes is itself a natural hand, where the raw
  // reading of a small, blurred hand in a dance video curled fingers one way and the next the other way (claws).
  // A hand the reader didn't find keeps its last shape and eases to relaxed over about a second. Before, the reading
  // was copied as it came.
  const HAND_HOLD = 1;   // (0.90, seconds: the least a Sims-style hand shape is held; the game's dances change 0.24 a second)
  const HAND_MIX_T = 60;   // (degrees, summed over the nine bends: how fast a farther shape's weight falls off)
  function naturalHands(detail) {
    const names = Object.keys(GAME_HANDS), flat = h => [...h.thumb, ...h.index, ...h.mid, ...h.pinky];
    const shapes = names.map(k => flat(GAME_HANDS[k])), relaxed = names.indexOf("relaxed");
    const out = detail.map(r => r && {...r});
    for (const sd of ["l", "r"]) {
      let last = null, gone = 0;
      // (the pass fills the fingers in between the frames it found the hand: a gap of up to six frames keeps that
      // filling, a longer one counts as not found)
      const seen = detail.map(r => !!r?.[sd] && r[sd + "Seen"] !== false);
      const gapAt = seen.map((x, f) => { if (x) return 0; let a = f, b = f; while (a >= 0 && !seen[a]) a--; while (b < seen.length && !seen[b]) b++; return b - a - 1; });
      const W = detail.map((r, f) => {
        if (r?.[sd] && (seen[f] || gapAt[f] <= 6)) {
          const v = flat(r[sd]), d = shapes.map(sh => sh.reduce((s2, x, k) => s2 + Math.abs(x - v[k]), 0)), lo = Math.min(...d);
          const w = d.map(x => Math.exp(-(x - lo) / HAND_MIX_T)), sw = w.reduce((a, b) => a + b, 0);
          last = w.map(x => x / sw); gone = 0;
          return last;
        }
        if (!last) return null;
        gone++;   // (not found: towards relaxed, all the way after about a second)
        const k = Math.min(1, gone / 15);
        return last.map((x, j) => x * (1 - k) + (j === relaxed ? k : 0));
      });
      const firstSeen = W.findIndex(Boolean);
      if (firstSeen < 0) continue;
      for (let f = 0; f < firstSeen; f++) W[f] = W[firstSeen];
      // (eased both ways over neighbouring frames, so a shape comes in over about three frames each side)
      const E = W.map((w, f) => { const acc = w.map(() => 0); let sw = 0; for (let k = -3; k <= 3; k++) { const o = W[f + k]; if (!o) continue; const wt = 4 - Math.abs(k); o.forEach((x, j) => { acc[j] += wt * x; }); sw += wt; } return acc.map(x => x / sw); });
      E.forEach((w, f) => {
        if (!out[f]) return;
        const v = shapes[0].map((_, k) => shapes.reduce((s2, sh, j) => s2 + w[j] * sh[k], 0));
        out[f][sd] = {thumb: v.slice(0, 3), index: v.slice(3, 5), mid: v.slice(5, 7), pinky: v.slice(7, 9)};
      });
    }
    return out;
  }
  // (0.71) "Move like a Sims 2 animation" for the face too: each frame's face matched to the nearest of the game's own
  // expressions (S.expressions, read from the game) or none, on the shapes both have. A new one only once it's been
  // nearer for three frames, eased in over 0.4 s, and drawn as the game draws it (every shape the expression has) at
  // the person's strength. The jaw keeps the person's own opening (0.72: while they talk, the game's slow flap instead)
  // and where they look stays theirs.
  // Gives {names, rows} or null when the game's expressions aren't to hand.
  // Matched on the shapes the face reading sees: not the nose scrunch (never read on a Sim's face, though most of the
  // game's expressions use it), and the jaw counted twice (it's what tells a laugh from a smile, surprise from
  // interest). On the expression exam (8 game Sims wearing each of the 18 expressions and none, at full and 0.6
  // strength: StudioBench.exprExam) it picked the right one 85 times in 304 (all nine shapes alike: 47), kept 6 of 8
  // neutral faces neutral (2), and came closest to the game's own weights (0.364 a shape, the plain copy 0.425).
  const STYLE_FACE = ["l_brow", "r_brow", "l_eye", "r_eye", "l_ycorner", "r_ycorner", "zt_mouth", "zb_mouth"], STYLE_W = [1, 1, 1, 1, 1, 1, 1, 2];
  function gameFace(detail, ex = S.expressions) {
    const keys = Object.keys(ex || {}).filter(k => ex[k] && typeof ex[k] === "object");
    if (!keys.length || !detail?.some(r => r?.face)) return null;
    const names = [...new Set(["zb_mouth", ...keys.flatMap(k => Object.keys(ex[k]).filter(n => /^[a-z_]+$/.test(n)))])].sort().concat(["look_x", "look_y"]);
    const E = keys.map(k => STYLE_FACE.map(n => ex[k][n] || 0)), EE = E.map(e => e.reduce((t, x, i) => t + STYLE_W[i] * x * x, 0));
    const pickOf = fv => {   // [expression or -1, strength]: a face that has moved enough, and one that explains at least 40% of it at a quarter strength or more
      const v = STYLE_FACE.map(n => fv[n] || 0), n0 = v.reduce((t, x, i) => t + STYLE_W[i] * x * x, 0);
      let best = -1, bs = 0, be = n0 * 0.6;
      if (n0 < 0.3) return [-1, 0];
      E.forEach((e, k) => {
        if (!EE[k]) return;
        const sv = Math.max(0, Math.min(1.2, v.reduce((t, x, i) => t + STYLE_W[i] * x * e[i], 0) / EE[k])), err = v.reduce((t, x, i) => t + STYLE_W[i] * (x - sv * e[i]) ** 2, 0);
        if (sv >= 0.25 && err < be) { best = k; bs = sv; be = err; }
      });
      return [best, bs];
    };
    const raw = detail.map(r => r?.face ? pickOf(r.face) : null);
    let cur = null, want = null, run = 0;
    const held = raw.map(p => {   // (the same three-frame rule as the hands: no flicker between two near ones)
      if (!p) return cur;
      if (cur === null) cur = p[0];
      else if (p[0] !== cur) { if (p[0] === want) run++; else { want = p[0]; run = 1; } if (run >= 3) { cur = p[0]; run = 0; } }
      else run = 0;
      return cur;
    });
    const strength = held.map((k, f) => {   // (its strength over about half a second, among the frames that chose it)
      if (k === null || k < 0) return 0;
      let t = 0, n = 0;
      for (let o = -3; o <= 3; o++) { const p = raw[f + o]; if (p && p[0] === k) { t += p[1]; n++; } }
      return n ? Math.min(1, t / n) : 0.5;
    });
    const poseOf = (k, sv) => Object.fromEntries(names.map(n => [n, k !== null && k >= 0 ? (ex[keys[k]][n] || 0) * sv : 0]));
    const EASE = Math.round(0.4 * MOTION_FPS);
    // (0.72, C9) talking as the game does it: no lip sync (its 252 talk clips are keyed by hand), the jaw opening and
    // closing about 1.4 times a second (talk_face_channels.json) while the person talks, as wide as they open theirs.
    // Talking: their jaw moving over the half second round the frame; it flaps from shut, so it starts and stops closed.
    const jaw = detail.map(r => r?.face ? r.face.zb_mouth || 0 : null), HALF = Math.round(0.5 * MOTION_FPS);
    const talk = jaw.map((_, f) => {
      const w = []; for (let o = -HALF; o <= HALF; o++) if (jaw[f + o] != null) w.push(jaw[f + o]);
      if (w.length < HALF) return 0;
      const m = w.reduce((a, b) => a + b, 0) / w.length, sd = Math.sqrt(w.reduce((a, b) => a + (b - m) ** 2, 0) / w.length);
      return sd >= 0.05 ? Math.min(1, [...w].sort((a, b) => a - b)[Math.floor(0.9 * (w.length - 1))]) : 0;
    });
    // (when the talking stops, the flap opening at the time closes over the rest of its cycle, so the jaw doesn't snap)
    let phase = 0, amp = 0;
    const flap = talk.map(a => {
      if (a) amp = a;
      else if (phase % 1 === 0) return 0;
      phase += 1.4 / MOTION_FPS;
      if (!a && Math.floor(phase) !== Math.floor(phase - 1.4 / MOTION_FPS)) { phase = 0; return 0; }
      return amp * (0.5 - 0.5 * Math.cos(2 * Math.PI * phase));
    });
    let from = null, since = EASE, prevK, last = poseOf(-1, 0);
    const rows = detail.map((r, f) => {
      const k = held[f];
      if (k !== prevK) { from = last; since = 0; prevK = k; }
      const target = poseOf(k, strength[f]), w = since >= EASE ? 1 : (t => t * t * (3 - 2 * t))(++since / EASE);
      const out = Object.fromEntries(names.map(n => [n, from && w < 1 ? from[n] + (target[n] - from[n]) * w : target[n]]));
      const fv = r?.face;
      if (fv) { out.zb_mouth = Math.max(out.zb_mouth || 0, talk[f] || flap[f] ? flap[f] : fv.zb_mouth || 0); out.look_x = fv.look_x || 0; out.look_y = fv.look_y || 0; }
      else { out.zb_mouth = last.zb_mouth || 0; out.look_x = last.look_x || 0; out.look_y = last.look_y || 0; }
      last = out;
      return out;
    });
    return {names, rows, picks: held.map(k => k !== null && k >= 0 ? keys[k] : "")};
  }
  function headFromFace(pts, detail) {
    const mid = (a, b) => a.map((v, k) => (v + b[k]) / 2), med = xs => xs.sort((x, y) => x - y)[xs.length >> 1] || 0;
    const halfW = med(pts.map(p => Math.hypot(p[7][0] - p[8][0], p[7][1] - p[8][1], p[7][2] - p[8][2]) / 2));
    const nose = med(pts.map(p => { const m = mid(p[7], p[8]); return Math.hypot(p[0][0] - m[0], p[0][1] - m[1], p[0][2] - m[2]); }));
    const out = pts.map((p, f) => {
      const h = detail[f]?.head;
      if (!h || detail[f].headSeen === false) return p;   // (the face not seen, as in a spin: the body model has the head)
      const ahead = M.unit(h.slice(0, 3)), left = M.unit(h.slice(3, 6)), m = mid(p[7], p[8]), q = p.map(v => v.slice());
      for (let k = 0; k < 3; k++) {
        q[7][k] = m[k] + left[k] * halfW; q[8][k] = m[k] - left[k] * halfW;   // (MediaPipe's 7 is the left ear)
        q[0][k] = m[k] + ahead[k] * nose;
      }
      return q;
    });
    out.cuts = pts.cuts; out.root = pts.root; if (pts.fresh) out.fresh = true; if (pts.beats) out.beats = pts.beats; if (pts.lib) out.lib = pts.lib; if (pts.pairPlan) out.pairPlan = pts.pairPlan;
    return out;
  }
  // (0.87) the wrist's turn from the hand reader's palm where it found the hand: the body reader's index and little-
  // finger points (19/20 and 17/18) put on the lines the hand reader has from the wrist to those knuckles, at their own
  // distance from the wrist, so the hand turns as the palm does. The body reader's three hand points are rough (it
  // reads the whole body at once); its palm was often bent well off the person's.
  let PALM_MIX = 0.5;
  function palmFromHand(pts, detail) {
    const out = pts.map((p, f) => {
      const r = detail[f];
      if (!p || !r || !(r.lPalm || r.rPalm)) return p;
      const q = p.map(v => v.slice());
      for (const [s, wr, pk, ix] of [["l", 15, 17, 19], ["r", 16, 18, 20]]) {
        const pl = r[s + "Palm"];
        if (!pl) continue;
        const reach = (k, dir) => { const L = Math.hypot(p[k][0] - p[wr][0], p[k][1] - p[wr][1], p[k][2] - p[wr][2]) || 0.08, own = M.unit(M.sub(p[k], p[wr])), hd = M.unit(dir), u = M.unit(own.map((c, j) => (1 - PALM_MIX) * c + PALM_MIX * hd[j])); for (let c = 0; c < 3; c++) q[k][c] = p[wr][c] + u[c] * L; };
        reach(ix, pl[0]); reach(pk, pl[1]);
      }
      return q;
    });
    out.cuts = pts.cuts; out.root = pts.root; if (pts.fresh) out.fresh = true; if (pts.beats) out.beats = pts.beats; if (pts.lib) out.lib = pts.lib; if (pts.pairPlan) out.pairPlan = pts.pairPlan;
    return out;
  }
  // ref (optional, for the measuring harness): other points to score against, so runs made different ways are
  // measured against the same thing
  // style (0.30): "game" moves it like a Sims 2 animation (gameStyle)
  function motionFrom(a, pts, feet, keepReport = true, quick = false, detail = null, ref = null, style = "") {
    const base = M.copySk(a.start0 || a.sk), frames = [];
    // (0.30) with the face copied, the head turns as the face model has it: the ears and nose are placed round where
    // the body model has the head, turned as the face is (its ahead and left), so the head's turn comes from it
    if (detail?.some(r => r?.head)) pts = headFromFace(pts, detail);
    if (CAPTURE.palm && detail?.some(r => r?.lPalm || r?.rPalm)) pts = palmFromHand(pts, detail);
    // (0.28) limbs pointing at the camera given their full length back first
    for (const p of (CAPTURE.depth && !quick ? M.fixDepth(pts) : pts)) frames.push(M.bodyFrame(p, frames.length ? frames[frames.length - 1].heading : null));
    // (0.87) a seated person's thighs, read sloping down from the front, raised to level so the Sim sits (M.seatFix)
    const seatW = CAPTURE.seat && !quick && CAPTURE.body ? M.seatFix(frames.map(f => f.pts)) : null;
    // (0.30) the way they face at the start: from the first frame they're clearly seen (hips their usual width apart),
    // not a blur at the start of a shot, whose guessed facing turned the whole copy sideways
    const hipW = frames.map(fr => Math.hypot(fr.pts[23][0] - fr.pts[24][0], fr.pts[23][1] - fr.pts[24][1])), hipMed = hipW.slice().sort((x, y) => x - y)[hipW.length >> 1] || 0;
    const firstCut = Math.min(frames.length, ...[...(pts.cuts || [])].filter(c => c > 0)), clear0 = hipW.findIndex((w, f) => f < firstCut && w >= 0.6 * hipMed);
    const clear = Math.max(0, clear0);   // (in the first shot: nothing clear there, the first frame)
    const rest = M.headRest(frames.map(f => f.pts)), h0 = frames[clear].heading, body = CAPTURE.body && !quick;   // (quick: only the turn is wanted)
    const lean = body ? M.leanFix(frames.map(f => f.pts)) : null;   // (0.31: the model's usual forward lean taken off)
    const hasHands = !!detail?.some(r => r?.l || r?.r), hasFace = !!detail?.some(r => r?.face);
    const fingerBones = hasHands ? ["l", "r"].flatMap(sd => Object.values(M.FINGER_BONES).flat().map(b => sd + "_" + b)).filter(n => base.at[n] !== undefined) : [];
    const bones = MOTION_BONES.filter(n => base.at[n] !== undefined).concat(fingerBones), q = [], lift = [], turn = [], tx = [], ty = [], face = [];
    // pass 1: each frame's pose from the points, with the limits (0.27: eased into rather than stopped dead)
    let was = 0, hb = h0;
    const P = frames.map((fr0, f) => {
      const fr = f < clear ? frames[clear] : fr0;   // (0.30: before they're clearly seen, as they are when they first are)
      const got = M.fromPoints(base, fr.pts, {rest, feet, lean});
      const limits = S.scene.free ? 0 : body ? M.softClampPose(got.sk, base) : M.clampPose(got.sk, base);
      if (pts.cuts?.has(f)) hb = fr.heading - was;   // (0.29: a cut: the camera moved, not the person, so the turn carries on from where it was)
      was += M.wrap(M.wrap(fr.heading - hb) - was);   // (continuous: a full turn round keeps counting)
      return {sk: got.sk, lift: got.lift, fr, limits, h: was, hb, T: [0, 0]};
    });
    // (0.31) jumps in the body's turn and the hips' height put back now, before the feet and the travel use them
    if (body && P.length > 2) {
      const lifts = M.steadyNumbers(P.map(p => p.lift), 0.03), hs = M.steadyNumbers(P.map(p => p.h), 0.1);
      P.forEach((p, f) => {
        const pi = M.bodyRoot(p.sk);
        if (pi !== undefined && lifts[f] !== p.lift) { const Wd = M.world(p.sk), pp = p.sk.parent[pi]; p.sk.t[pi] = M.add(p.sk.t[pi], M.qrot(pp < 0 ? [0, 0, 0, 1] : M.conj(Wd[pp].q), [0, 0, lifts[f] - p.lift])); }
        p.lift = lifts[f]; p.h = hs[f];
      });
    }
    // (0.55) the way they face the camera, in every shot: the Sim faces the scene's camera as the person faces the
    // video's (their place's own turn is where the camera is). Before, the turn counted from the first clear frame and
    // carried on across each cut, so someone a little turned at the start, or a cut from a new angle, left the Sim facing
    // away while the person faced the camera (Vroom Vroom: 35 to 70 degrees off). Within a shot every turn is kept as it
    // was; each shot is moved as a whole, by how far its turns are from the camera-facing ones in the middle of the shot,
    // so a cut changes the Sim's facing as the video's camera changed.
    const FRONT = -Math.PI / 2;   // (bodyFrame's heading for someone facing the camera)
    if (P.length) {
      const shotOf = new Array(P.length).fill(0);
      for (let f = 1; f < P.length; f++) shotOf[f] = shotOf[f - 1] + (pts.cuts?.has(f) ? 1 : 0);
      for (let s0 = 0, f = 0; f < P.length; s0 = f) {
        while (f < P.length && shotOf[f] === shotOf[s0]) f++;
        const ds = [];
        for (let g = Math.max(s0, clear); g < f; g++) { const d = M.wrap(P[g].fr.heading - FRONT - P[g].h); ds.push(ds.length ? ds[0] + M.wrap(d - ds[0]) : d); }
        if (!ds.length) for (let g = s0; g < f; g++) ds.push(M.wrap(P[g].fr.heading - FRONT - P[g].h));
        ds.sort((x, y) => x - y);
        let off = ds[ds.length >> 1];
        if (s0 > 0) { const jump = P[s0].h + off - P[s0 - 1].h; off -= 2 * Math.PI * Math.round(jump / (2 * Math.PI)); }   // (the short way round at the cut)
        for (let g = s0; g < f; g++) P[g].h += off;
      }
    }
    // pass 1b (0.29): limbs out of view. A hand or foot out of the picture (the model only guesses at it there)
    // doesn't steer the limb: it keeps the pose it last had in view, easing to the Sim's own relaxed pose over a
    // second or so, and eases back into what the video shows when it comes back. With both legs out of view the hips'
    // rise and fall isn't taken from guessed ankles either: the last height seen is kept, easing back to standing
    // over a few seconds.
    const unseen = {}, footSeen = {};
    if (body && pts.length > 1) {
      const SETS = [["l_upperarm", "l_forearm", "l_hand", 13, 15], ["r_upperarm", "r_forearm", "r_hand", 14, 16], ["l_thigh", "l_calf", "l_foot", 25, 27], ["r_thigh", "r_calf", "r_foot", 26, 28]];
      // (out of view: outside the picture, which the anchoring marks as OUT_OF_VIEW. The model's own low "seen" score
      // inside the picture isn't enough: it gives one to crossed legs under a sari, which are plainly there.) Each
      // point eased over seven frames: the upper arm (thigh) goes by the elbow (knee), the rest by the hand (foot).
      const seenOf = i => { const raw = pts.map(f => f[i][3] > OUT_OF_VIEW / 2 ? 1 : 0); return raw.map((_, f) => { let s2 = 0, n = 0; for (let k = -3; k <= 3; k++) if (raw[f + k] !== undefined) { s2 += raw[f + k]; n++; } return s2 / n; }); };
      const sees = SETS.map(([, , , mi, en]) => { const m = seenOf(mi), e = seenOf(en); return {m, e: e.map((x, f) => Math.min(x, m[f]))}; });
      SETS.forEach(([a1, b1, c1], k) => {
        const {m, e} = sees[k];
        unseen[a1] = e.filter(x => x < 0.5).length / e.length;
        if (e.every(x => x > 0.999)) return;
        for (const n of [a1, b1, c1]) {
          const b = base.at[n], w = n === a1 ? m : e;
          if (b === undefined || w.every(x => x > 0.999)) continue;
          let hold = null;
          // (0.86, pts.fresh: a music video's new shot is a new moment, so a limb out of view there starts from the
          // relaxed pose, not as last seen in the shot before: Vroom Vroom's singer sat down in a waist-up close-up)
          const fb = P.map((p, f) => { if (pts.fresh && pts.cuts?.has(f)) hold = null; return (hold = w[f] > 0.999 ? p.sk.q[b].slice() : hold ? M.slerp(hold, base.q[b], 0.06) : base.q[b].slice()); });
          P.forEach((p, f) => { if (w[f] < 0.999) p.sk.q[b] = M.slerp(fb[f], p.sk.q[b], w[f]); });
        }
      });
      footSeen.l_foot = sees[2].e; footSeen.r_foot = sees[3].e;
      const legs = sees[2].e.map((x, f) => Math.min(x, sees[3].e[f]));
      if (legs.some(x => x < 0.999)) {
        let hold = 0;
        P.forEach((p, f) => {
          if (pts.fresh && pts.cuts?.has(f)) hold = 0;   // (0.86: as above, a new shot starts standing)
          hold = legs[f] > 0.999 ? p.lift : hold * 0.98;   // (back to standing over about three seconds)
          if (legs[f] >= 0.999) return;
          const want = legs[f] * p.lift + (1 - legs[f]) * hold, Wd = M.world(p.sk), pi = M.bodyRoot(p.sk), pp = p.sk.parent[pi];
          p.sk.t[pi] = M.add(p.sk.t[pi], M.qrot(pp < 0 ? [0, 0, 0, 1] : M.conj(Wd[pp].q), [0, 0, want - p.lift]));
          p.lift = want;
        });
      }
    }
    const turned = (p, v) => { const c = Math.cos(p.h), sn = Math.sin(p.h); return [c * v[0] - sn * v[1], sn * v[0] + c * v[1], v[2]]; };
    const unturned = (p, v) => { const c = Math.cos(-p.h), sn = Math.sin(-p.h); return [c * v[0] - sn * v[1], sn * v[0] + c * v[1], v[2]]; };
    const FEET = ["l_foot", "r_foot"].filter(n => base.at[n] !== undefined && LIMBS[n]);
    // pass 2 (0.27): planted feet stay where they landed and the hips carry the body across the floor (travel), the
    // way a foot-skate clean-up does: a foot is planted while it's within 3.5 cm of the floor (the low tenth of the
    // clip's foot heights) for 2 frames or more; while planted, the travel is what keeps it on its spot
    // (0.31) the path from the picture (cleanTrack's root, the camera standing still), in the Sim's own terms: the
    // way the person faced at the start is the way the Sim faces, so their path turns with them; from the first
    // clear frame. Someone walking towards the camera comes forward, walking away goes back, sideways goes across.
    // (each step turned by its own shot's facing, hb: after a cut the camera looks from somewhere else)
    let path = null;
    if (body && pts.root) {
      let acc = [0, 0];
      path = pts.root.map((v, f) => {
        if (f <= clear) return [0, 0];
        // (0.55: the camera is at the front of the Sim's place, as the turn above has it, so across the picture is the
        // Sim's side to side and away from the camera is their back)
        const rot = Math.PI / 2 - FRONT, cr = Math.cos(rot), sr = Math.sin(rot), d = [v[0] - pts.root[f - 1][0], v[1] - pts.root[f - 1][1]];
        acc = [acc[0] + cr * d[0] - sr * d[1], acc[1] + sr * d[0] + cr * d[1]];
        return acc.slice();
      });
    }
    // (a path no one walks: faster than 2 m a second, or over 6 m deep, is a camera zooming or moving that the background
    // didn't show (a dark set): the planted feet carry the body instead, as before)
    if (path) {
      const fps = MOTION_FPS, ds = pts.root.map(v => v[1]);
      const across0 = !!pts.root.across, fast = path.some((v, f) => f > clear && Math.hypot(v[0] - path[f - 1][0], across0 ? 0 : v[1] - path[f - 1][1]) * fps > 2.0);
      if (fast || (!across0 && Math.max(...ds) - Math.min(...ds) > 6)) path = null;
    }
    const across = !!pts.root?.across;   // (0.55: a camera that moved: the picture gives only across, the planted feet the rest)
    if (path && !(feet && FEET.length && P.length > 2)) P.forEach((p, f) => { p.T = across ? [path[f][0], 0] : path[f].slice(); });
    if (body && feet && FEET.length && P.length > 2) {
      const footAt = (p, n) => turned(p, M.world(p.sk)[base.at[n]].t);
      const zs = P.flatMap(p => FEET.map(n => footAt(p, n)[2])).sort((x, y) => x - y), floor = zs[Math.floor(zs.length * 0.1)];
      const low = P.map(p => FEET.map(n => footAt(p, n)[2] < floor + 0.035));
      const down = low.map((row, f) => row.map((v, k) => v && ((low[f - 1]?.[k]) || (low[f + 1]?.[k]))));
      const lock = {};
      let cur = [0, 0];
      P.forEach((p, f) => {
        const cands = [];
        if (pts.cuts?.has(f)) for (const n in lock) delete lock[n];   // (0.29: a cut: planted feet plant again, the travel carrying on)
        if (path) cur = across ? [path[f][0], cur[1]] : path[f].slice();   // (0.31: the body goes where the picture has it; planted feet stay put on the floor meanwhile)
        FEET.forEach((n, k) => {
          const at = footAt(p, n);
          // (0.86, pts.fresh, a music video's: a foot out of view isn't planted, so it goes with the body. Held at
          // standing, it sat on the floor and was planted, and the hips' path, from hips the model only guessed in a
          // waist-up close-up, bent the leg out to keep it there: Vroom Vroom's singer splayed her legs)
          if (!down[f][k] || (pts.fresh && footSeen[n] && footSeen[n][f] < 0.5)) { delete lock[n]; return; }
          // (a foot that slides more than 10 cm from its spot, as in a shuffle, lets go and plants again where it is;
          // following the picture's path, 18 cm: a longer hold crossed the legs of someone swaying on the spot)
          if (lock[n] && Math.hypot(at[0] + cur[0] - lock[n][0], at[1] + cur[1] - lock[n][1]) > (path ? 0.18 : 0.10)) delete lock[n];
          if (!lock[n]) lock[n] = [at[0] + cur[0], at[1] + cur[1], floor];
          cands.push([lock[n][0] - at[0], lock[n][1] - at[1]]);
        });
        if (cands.length && (!path || across)) { const y = cands.reduce((s2, c) => s2 + c[1], 0) / cands.length; cur = path ? [cur[0], y] : [cands.reduce((s2, c) => s2 + c[0], 0) / cands.length, y]; }
        p.T = cur.slice(); p.locks = {...lock};
      });
      // (the travel smoothed a little so a change of planted foot doesn't jolt; each planted foot then bent onto its spot)
      const Ts = P.map((_, f) => { let sx = 0, sy = 0, sw = 0; for (let k = -2; k <= 2; k++) { const o = P[f + k]; if (!o) continue; const w = 3 - Math.abs(k); sx += w * o.T[0]; sy += w * o.T[1]; sw += w; } return [sx / sw, sy / sw]; });
      P.forEach((p, f) => {
        p.T = Ts[f];
        for (const [n, L] of Object.entries(p.locks || {})) {
          const target = unturned(p, [L[0] - p.T[0], L[1] - p.T[1], L[2]]);
          if (M.len(M.sub(M.world(p.sk)[base.at[n]].t, target)) > 0.004) M.reach(p.sk, ...LIMBS[n], target);
        }
      });
    }
    // (0.27) hands brought back out of the chest; then, for every frame, any joint a reach bent past its limit is put
    // back at it (a hard stop only for those: joints already within their range aren't touched again)
    // (0.28) each wrist turned so the palm lies as the person's does, and, from the closer pass, every finger bent
    // (0.87: otherwise a mix of the game's own shapes nearest the person's, naturalHands, and each wrist eased into the
    // bends the game's dances use)
    const hands = style === "game" && detail ? gameHands(detail) : detail && CAPTURE.natural ? naturalHands(detail) : detail;   // (0.30: the game's own hand shapes)
    const gface = style === "game" && hasFace ? gameFace(detail) : null, faceNames = gface ? gface.names : FACE_CHANNELS;   // (0.71: the game's own expressions)
    if (body) P.forEach((p, f) => {
      for (const sd of ["l", "r"]) { M.palmTurn(p.sk, sd, p.fr.pts); if (CAPTURE.wrist) M.easeWrist(p.sk, base, sd); if (hands?.[f]?.[sd]) M.fingerPose(p.sk, sd, hands[f][sd]); }
    });
    let matched = null, pairing = null;
    if (body && style === "game") {
      // (0.91) the moves matched to the game's own dances, on the copy as it was before the pose-to-pose easing
      const lib = CAPTURE.match ? pts.lib : null, before = lib ? P.map(p => lib.bones.map(n => base.at[n] === undefined ? null : p.sk.q[base.at[n]].slice())) : null;
      const keys = gameStyle(P, base, pts.cuts, pts.beats);
      if (lib && keys) { matched = gameMoves(P, base, keys, lib, before, pts.cuts, pts.pairPlan || null); pairing = {lib, base, before, keys}; }   // (1.00: pairing, for copyTogether)
    }
    if (body) for (const p of P) { M.pushOut(p.sk, LIMBS); if (!S.scene.free) p.limits += M.clampPose(p.sk, base); }
    // (0.31) steadied, last: twitches (a joint far off for a frame while the frames either side agree) put back in
    // every bone, the hands' turn (from three noisy points of the hand) smoothed over about five frames, and jumps in
    // the hips' height and the body's turn put back. On the owner's dance clips most of the twitching was the wrists.
    if (body && P.length > 2) {
      for (const n of bones) {
        const i = base.at[n];
        if (i === undefined) continue;
        const st = M.steadyTurns(P.map(p => p.sk.q[i]), /^[lr]_hand$/.test(n) ? 1.0 : 0), leg = /^([lr])_(thigh|calf|foot|toe)/.exec(n);
        P.forEach((p, f) => { if (!leg || !p.locks?.[leg[1] + "_foot"]) p.sk.q[i] = st[f]; });   // (a leg bent onto a planted foot stays as it is)
      }
    }
    // (0.26) how close it comes, frame by frame, on the pose the Sim plays: joint distance after the best fit (3D and
    // across the picture), joints at their limits, limbs through the body, feet sliding while planted, and jitter
    const rep = {err3: 0, err2: 0, n: 0, limits: 0, hits: 0, slide: 0, planted: 0, jitter: 0, jn: 0, frames: frames.length};
    let prevFeet = null, prevJ = null, prevJ2 = null;
    for (const p of P) {
      const cam = [-Math.cos(p.fr.heading), Math.sin(p.fr.heading), 0];   // (the camera's direction in the person's own space)
      const sc = M.poseScore(p.sk, ref ? M.bodyFrame(ref[P.indexOf(p)], p.fr.heading).pts : p.fr.pts, cam);
      if (sc && isFinite(sc.err3) && isFinite(sc.err2)) { rep.err3 += sc.err3; rep.err2 += sc.err2; rep.n++; }
      rep.limits += p.limits;
      rep.hits += M.bodyHits(p.sk) ? 1 : 0;
      const Wg = M.world(p.sk), placed = v => { const w = turned(p, v); return [w[0] + p.T[0], w[1] + p.T[1], w[2]]; };   // (as the Sim stands: turned and carried)
      const ft = ["l_foot", "r_foot"].map(n => base.at[n] !== undefined ? placed(Wg[base.at[n]].t) : null);
      const lowest = Math.min(...ft.filter(Boolean).map(v => v[2]));
      if (prevFeet) ft.forEach((v, k) => { const u = prevFeet[k]; if (v && u && v[2] < lowest + 0.03 && u[2] < lowest + 0.03) { rep.slide += Math.hypot(v[0] - u[0], v[1] - u[1]); rep.planted++; } });
      prevFeet = ft;
      const J = M.SCORE_JOINTS.map(([b]) => base.at[b] !== undefined ? placed(Wg[base.at[b]].t) : null);
      if (prevJ && prevJ2) J.forEach((v, k) => { if (v && prevJ[k] && prevJ2[k]) { rep.jitter += M.len(M.add(M.sub(v, M.scale(prevJ[k], 2)), prevJ2[k])); rep.jn++; } });
      prevJ2 = prevJ; prevJ = J;
      for (const n of bones) {
        const r = p.sk.q[base.at[n]], s2 = Math.hypot(...r) || 1;
        q.push(...r.map(c => Math.max(-10000, Math.min(10000, Math.round(c / s2 * 1e4)))));
      }
      lift.push(Math.max(-3000, Math.min(3000, Math.round(p.lift * 1000))));
      turn.push(Math.max(-63000, Math.min(63000, Math.round(p.h * 1000))));
      tx.push(Math.max(-100000, Math.min(100000, Math.round(p.T[0] * 1000)))); ty.push(Math.max(-100000, Math.min(100000, Math.round(p.T[1] * 1000))));
      if (hasFace) { const fi = P.indexOf(p), fv = (gface ? gface.rows[fi] : detail[fi]?.face) || {}; for (const n of faceNames) face.push(Math.max(-3000, Math.min(3000, Math.round((fv[n] || 0) * 1000)))); }
    }
    const report = {err3: rep.n ? rep.err3 / rep.n : null, err2: rep.n ? rep.err2 / rep.n : null, limits: rep.frames ? rep.limits / rep.frames : 0,
                    hits: rep.frames ? rep.hits / rep.frames : 0, slide: rep.planted ? rep.slide / rep.planted : 0, jitter: rep.jn ? rep.jitter / rep.jn : 0, frames: rep.frames};
    if (keepReport) MOTION_REPORTS.set(a?.rec?.guid || "", report);
    const travels = tx.some(Boolean) || ty.some(Boolean);
    if (detail) report.hands = detail.handsSeen ?? null, report.face = detail.faceSeen ?? null;
    if (matched) report.matched = matched;
    report.unseenArms = Math.max(unseen.l_upperarm || 0, unseen.r_upperarm || 0); report.unseenLegs = Math.max(unseen.l_thigh || 0, unseen.r_thigh || 0);
    const cutList = [...(pts.cuts || [])].filter(c => c > 0 && c < turn.length).sort((x, y) => x - y).slice(0, 400);   // (0.55: where the shots change, so nothing is blended across them)
    const res = {fps: MOTION_FPS, bones, q, lift, turn, ...(style === "game" ? {style: "game"} : {}), ...(travels ? {x: tx, y: ty} : {}), ...(cutList.length ? {cuts: cutList} : {}), ...(hasFace ? {face: {names: faceNames.slice(), v: face}} : {}), report};
    if (pairing) Object.defineProperty(res, "pairing", {value: pairing});   // (not kept: left out when the motion is copied or saved)
    return res;
  }
  // (0.28) the closer pass, for the people being copied: each frame, a square round each wrist for MediaPipe's hand model
  // (its 21 points give every finger's bend) and, if asked, one round the head for the face model (its 52 face
  // movements); then each value smoothed over the clip, gaps filled between the frames where it was seen
  async function handModel() {
    return mpTask("HandLandmarker",
      {baseOptions: {modelAssetPath: "/studio/mp/hand_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numHands: 2, minHandDetectionConfidence: 0.3, minHandPresenceConfidence: 0.3});
  }
  async function faceMoveModel() {
    return mpTask("FaceLandmarker",
      {baseOptions: {modelAssetPath: "/studio/mp/face_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numFaces: 1, minFaceDetectionConfidence: 0.3, outputFaceBlendshapes: true,
       outputFacialTransformationMatrixes: true});   // (0.30: the head's turn too)
  }
  // the face's movements as the Sim's own face shapes (-1 to 1; the same shapes the game's expressions and Face sliders
  // use), from MediaPipe's names (theirs are from the person's point of view, as ours are). Which way each shape goes
  // is the game's: its own expressions have surprise at brows -1 and frown at +0.7 (so up is negative), kiss and wink at
  // eyelids +1 (closed), laughing and yelling at jaw +1 (open), and pout at lips +1
  const faceFrom = b => {
    const g = n => b[n] || 0, c = v => Math.max(-1, Math.min(1, v));
    return {l_brow: c(g("browDownLeft") - g("browInnerUp") * 0.5 - g("browOuterUpLeft")), r_brow: c(g("browDownRight") - g("browInnerUp") * 0.5 - g("browOuterUpRight")),
            l_eye: c(g("eyeBlinkLeft") - 0.5 * g("eyeWideLeft")), r_eye: c(g("eyeBlinkRight") - 0.5 * g("eyeWideRight")),
            l_ycorner: c(g("mouthSmileLeft") - g("mouthFrownLeft")), r_ycorner: c(g("mouthSmileRight") - g("mouthFrownRight")),
            zb_mouth: c(g("jawOpen")), zt_mouth: c(0.5 * (g("mouthUpperUpLeft") + g("mouthUpperUpRight")) + 0.7 * g("mouthPucker")),
            l_cheekpuff: c(g("cheekPuff")), r_cheekpuff: c(g("cheekPuff")), l_scrunch: c(g("noseSneerLeft")), r_scrunch: c(g("noseSneerRight")),
            // (0.30) where they look: to their left (the left eye looking out, the right one in) and up; ours, not a
            // face shape, drawn by sliding the eye texture as the game does (s3view gaze)
            look_x: c(0.7 * (g("eyeLookOutLeft") + g("eyeLookInRight") - g("eyeLookInLeft") - g("eyeLookOutRight"))),
            look_y: c(0.7 * (g("eyeLookUpLeft") + g("eyeLookUpRight") - g("eyeLookDownLeft") - g("eyeLookDownRight")))};
  };
  const FACE_CHANNELS = ["l_brow", "r_brow", "l_eye", "r_eye", "l_ycorner", "r_ycorner", "zb_mouth", "zt_mouth", "l_cheekpuff", "r_cheekpuff", "l_scrunch", "r_scrunch", "look_x", "look_y"];
  // (0.58) A second, harder look at the frames of a chosen person that can't be right, before their movement is made.
  // Suspect (sizes taken shot by shot): the body collapsed, torso under 45% and the whole body under 60% of their
  // usual size in the picture (the model lost them and guessed; a bow only shrinks the torso); an arm or leg longer
  // than it can be (1.35 times its usual longest); a joint that leaps out and straight back (over 0.9 of a torso from
  // both frames either side while those agree); and short gaps inside a shot where they weren't found (up to 1.5 s). Each is looked at again with the heavy model, on a
  // square round where the frames either side put them: as it is, wider, brightened (dark clothes on a dark set),
  // and mirrored (the model's own second opinion on left and right). The answer kept is the one closest to what the
  // frames either side say (in torso lengths), if it's close enough; a suspect frame nothing explains is dropped,
  // and filled from either side like a frame where they weren't seen. The Golden run measured this (README 0.58).
  const LIMB2D = [[11, 13], [13, 15], [12, 14], [14, 16], [23, 25], [25, 27], [24, 26], [26, 28]];
  const BODY12 = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28];
  // the frames that can't be right, and why ("collapsed", "limb", "leap", "gap"), with what the second look needs
  // (W, H: the picture's size in pixels)
  function suspectFrames(tr, W, H, step = 1 / MOTION_FPS) {
    const n = tr.f.length, px = (p, i) => [p.img[i][0] * W, p.img[i][1] * H];
    const shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (tr.cuts?.has(f) ? 1 : 0);
    const torso = p => { const a = px(p, 11), b = px(p, 12), c = px(p, 23), d = px(p, 24); return Math.hypot((a[0] + b[0] - c[0] - d[0]) / 2, (a[1] + b[1] - c[1] - d[1]) / 2); };
    const med = arr => { const s2 = arr.filter(x => x > 0).sort((x, y) => x - y); return s2.length ? s2[s2.length >> 1] : 0; };
    const T = tr.f.map(p => p?.img?.length === 33 ? torso(p) : 0);
    if (!med(T)) return null;
    const pct = (arr, q) => { const s2 = arr.filter(x => x > 0).sort((x, y) => x - y); return s2.length ? s2[Math.min(s2.length - 1, Math.floor(q * s2.length))] : 0; };
    const limbLen = (p, a, b) => Math.hypot(px(p, a)[0] - px(p, b)[0], px(p, a)[1] - px(p, b)[1]);
    const tall = p => { const ys = BODY12.map(i => p.img[i][1] * H), xs = BODY12.map(i => p.img[i][0] * W); return Math.max(Math.max(...ys) - Math.min(...ys), Math.max(...xs) - Math.min(...xs)); };
    // (sizes shot by shot: a close-up and a wide shot of the same person differ several times over. A shot with too few
    // frames of them to say takes the whole clip's.)
    const sizes = frames => { const ps = frames.map(f => tr.f[f]).filter(p => p?.img?.length === 33);
      return {T: med(ps.map(torso)), tall: med(ps.map(tall)), top: LIMB2D.map(([a, b]) => pct(ps.map(p => limbLen(p, a, b)), 0.9)), n: ps.length}; };
    const all = sizes([...Array(n).keys()]), byShot = new Map();
    for (let f = 0; f < n; f++) { if (!byShot.has(shot[f])) byShot.set(shot[f], []); byShot.get(shot[f]).push(f); }
    const sz = new Map([...byShot].map(([k, fs]) => { const z = sizes(fs); return [k, z.n >= 6 && z.T ? z : all]; }));
    const mT = f => sz.get(shot[f]).T;
    const good = new Array(n).fill(false), why = new Array(n).fill("");
    for (let f = 0; f < n; f++) {
      const p = tr.f[f];
      if (!p?.img || p.img.length !== 33) continue;
      // (a bow or a crouch shrinks the torso, so collapsed means the whole body shrank too)
      const z = sz.get(shot[f]), medT = z.T;
      if (T[f] < 0.45 * medT && tall(p) < 0.6 * z.tall) { why[f] = "collapsed"; continue; }
      if (LIMB2D.some(([a, b], j) => z.top[j] > 0 && limbLen(p, a, b) > 1.35 * z.top[j])) { why[f] = "limb"; continue; }
      // (a leap: a joint far from both frames either side while they agree with each other: out and straight back, not
      // a fast arm swinging through)
      const q0 = tr.f[f - 1], q1 = tr.f[f + 1];
      if (q0?.img?.length === 33 && q1?.img?.length === 33 && shot[f - 1] === shot[f] && shot[f + 1] === shot[f]
          && BODY12.some(i => { const a = [q0.img[i][0] * W, q0.img[i][1] * H], b = [q1.img[i][0] * W, q1.img[i][1] * H], c = px(p, i);
            return Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.5 * medT && Math.min(Math.hypot(c[0] - a[0], c[1] - a[1]), Math.hypot(c[0] - b[0], c[1] - b[1])) > 0.9 * medT; })) { why[f] = "leap"; continue; }
      good[f] = true;
    }
    const todo = [], dir = new Array(n).fill(0);
    for (let f = 0; f < n; f++) {
      if (why[f]) todo.push(f);
      else if (!tr.f[f]) {   // (not found: a short gap inside the shot, with them found on both sides)
        let a = f - 1, b = f + 1;
        while (a >= 0 && !tr.f[a] && shot[a] === shot[f]) a--;
        while (b < n && !tr.f[b] && shot[b] === shot[f]) b++;
        const inA = a >= 0 && tr.f[a] && shot[a] === shot[f], inB = b < n && tr.f[b] && shot[b] === shot[f];
        if (inA && inB && (b - a) * step <= 1.5) { why[f] = "gap"; todo.push(f); }
        // (lost at the start or end of a shot: looked for up to 2 s from where they were last seen, frame by frame, so
        // the Sim only eases to a relaxed stance if they've really gone)
        else if ((inA && !inB && (f - a) * step <= 2) || (inB && !inA && (b - f) * step <= 2)) { why[f] = "tail"; dir[f] = inA ? 1 : -1; todo.push(f); }
      }
    }
    return {todo, why, good, shot, mT, torso, px, dir};
  }
  async function secondLook(v, tr, from, step, job = {off: false}, tick = null) {
    const n = tr.f.length, W = v.videoWidth, H = v.videoHeight, sf = suspectFrames(tr, W, H, step);
    if (!sf) return {suspect: 0, fixed: 0, dropped: 0, found: 0};
    const {todo, why, good, shot, mT, torso, dir} = sf;
    // (where the frames either side put them: their 33 points straight between the nearest good frames in this shot)
    const expect = f => {
      let a = f - 1, b = f + 1;
      while (a >= 0 && !(good[a] && shot[a] === shot[f])) a--;
      while (b < n && !(good[b] && shot[b] === shot[f])) b++;
      const A = a >= 0 ? tr.f[a] : null, B = b < n ? tr.f[b] : null;
      if (!A && !B) return null;
      if (!A || !B) return {img: (A || B).img, span: Math.abs(f - (A ? a : b)), one: true};
      const w = (f - a) / (b - a);
      return {img: A.img.map((q, i) => [q[0] + (B.img[i][0] - q[0]) * w, q[1] + (B.img[i][1] - q[1]) * w]), span: Math.min(f - a, b - f), one: false};
    };
    const gap = (p, E, f) => BODY12.reduce((t, i) => t + Math.hypot((p.img[i][0] - E.img[i][0]) * W, (p.img[i][1] - E.img[i][1]) * H), 0) / BODY12.length / mT(f);
    const lost = f => why[f] === "gap" || why[f] === "tail";
    const res = {suspect: todo.filter(f => !lost(f)).length, fixed: 0, dropped: 0, found: 0, gaps: todo.filter(lost).length, frames: []};
    // (tails in order away from where they were last seen, so each frame found is the next one's guide; a tail stops at
    // the first frame where they aren't found)
    const order = [...todo.filter(f => why[f] !== "tail"), ...todo.filter(f => dir[f] === 1).sort((x, y) => x - y), ...todo.filter(f => dir[f] === -1).sort((x, y) => y - x)];
    const stopped = new Set(), key = f => shot[f] + ":" + dir[f];
    if (!todo.length) return res;
    let fine = null;
    try {
      fine = await poseWorkers("IMAGE", 2, CAPTURE.heavy, 1).catch(() => poseModel("IMAGE", 2, false));
      for (let q = 0; q < order.length; q++) {
        if (job.off) return res;
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
        tick?.(q, order.length);
        const f = order[q];
        if (why[f] === "tail" && (stopped.has(key(f)) || !(tr.f[f - dir[f]] && shot[f - dir[f]] === shot[f]))) continue;   // (a tail goes one frame at a time from where they were)
        const E = expect(f);
        if (!E) { if (!lost(f)) { tr.f[f] = null; res.dropped++; } continue; }
        await seekTo(v, from + f * step);
        const medT = mT(f), hx = (E.img[23][0] + E.img[24][0]) / 2 * W, hy = (E.img[23][1] + E.img[24][1]) / 2 * H, side = 3.4 * medT;
        const cands = [];
        for (const [sd, lift, flip] of [[side, false, false], [side * 1.5, false, false], [side, true, false], [side, false, true]]) {
          for (const c of await lookClose(v, hx, hy - 0.2 * medT, sd, fine, sd, lift, flip)) if (c.img.length === 33 && sanePose(c, W / H)) cands.push(c);
        }
        const keepAt = (why[f] === "gap" ? 0.25 : why[f] === "tail" ? 0.3 : E.one ? 0.45 : 0.35) + 0.03 * Math.min(E.span, 5);   // (further from good frames: a little more room; a gap, found from nothing, less)
        const tE = torso({img: E.img});
        let best = null, bd = Infinity;
        for (const c of cands) { const d = gap(c, E, f), tc = torso(c); if (d < bd && tc >= 0.7 * tE && tc <= 1.4 * tE) { bd = d; best = c; } }   // (their own size there, not someone nearer or further away)
        const was = tr.f[f] && !lost(f) ? gap(tr.f[f], E, f) : Infinity;
        if (best && bd < keepAt && bd < was) {
          tr.f[f] = {...(tr.f[f] || {}), ...best, again: why[f]};
          if (why[f] === "tail") good[f] = true;   // (the next frame of the tail is guided by this one)
          res[lost(f) ? "found" : "fixed"]++;
        } else if (why[f] === "tail") stopped.add(key(f));
        else if (!lost(f)) { tr.f[f] = null; res.dropped++; }
        res.frames.push([f, why[f], best ? +bd.toFixed(3) : null]);
      }
    } finally { if (fine) try { fine.close(); } catch {} }
    return res;
  }
  // (0.59) Back turned or facing? The pose model sometimes believes someone faces the camera while their back is to it
  // (or the reverse): then its depth and its left and right are both the wrong way round, and the Sim faces the wrong
  // way with its knees bending backwards. Its own points can't tell (they agree with its belief), so the face model
  // is asked instead, on a square round the head every third frame: a clear head with no face is a back turned, a face
  // found is someone facing. Where, over at least a second, the body says plainly one thing (within 60 degrees of
  // facing the camera, or of facing away) and the face plainly the other (seven looks in ten), that stretch is turned
  // round properly: depth reversed and left and right swapped (MIRROR_PT), which keeps every point where it is in the
  // picture. Works on the copy of the track secondLook uses.
  async function facingCheck(v, tr, from, step, job = {off: false}) {
    const n = tr.f.length, W = v.videoWidth, H = v.videoHeight, res = {looked: 0, turned: 0, stretches: 0};
    const shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (tr.cuts?.has(f) ? 1 : 0);
    const belief = tr.f.map(p => { if (!p?.w || p.w.length < 33) return null; const a = M.wrap(M.bodyFrame(p.w).heading + Math.PI / 2); return Math.abs(a) < Math.PI / 3 ? "front" : Math.abs(a) > 2 * Math.PI / 3 ? "back" : null; });
    const saw = new Array(n).fill(null);   // ("face", "noface" or null: not asked, or the head too small to say)
    let fm = null;
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const g = cv.getContext("2d", {willReadFrequently: true});
    try {
      fm = await faceModelOnce();
      for (let f = 0; f < n; f += 3) {
        if (job.off) return res;
        const p = tr.f[f];
        if (!belief[f] || !p?.img || p.img.length < 33) continue;
        // (the head in the picture and the model sure of it: a head cut off at the top, or behind someone, isn't a back)
        if ([0, 7, 8].some(i => p.img[i][0] < 0.02 || p.img[i][0] > 0.98 || p.img[i][1] < 0.02 || p.img[i][1] > 0.98 || (p.w?.[i]?.[3] ?? 1) < 0.5)) continue;
        const hx = [0, 7, 8].map(i => p.img[i][0] * W), hy = [0, 7, 8].map(i => p.img[i][1] * H);
        const ear = Math.hypot((p.img[7][0] - p.img[8][0]) * W, (p.img[7][1] - p.img[8][1]) * H), sh = Math.hypot((p.img[11][0] - p.img[12][0]) * W, (p.img[11][1] - p.img[12][1]) * H);
        const head = Math.max(ear, 0.45 * sh);
        if (head < 22) continue;   // (too small to say)
        const cx = hx.reduce((a, b) => a + b) / 3, cy = hy.reduce((a, b) => a + b) / 3, side = 2.8 * head;
        await seekTo(v, from + f * step);
        const look = lift => {
          g.fillStyle = "#000"; g.fillRect(0, 0, 256, 256);
          if (lift) g.filter = "brightness(1.8) contrast(1.3)";
          g.drawImage(v, cx - side / 2, cy - side / 2, side, side, 0, 0, 256, 256);
          g.filter = "none";
          return (fm.detect(cv).faceLandmarks || []).filter(L => { const x = L[1].x, y = L[1].y; return x > 0.2 && x < 0.8 && y > 0.15 && y < 0.85; });   // (a face round the middle: theirs, not a neighbour's)
        };
        saw[f] = look(false).length || look(true).length ? "face" : "noface"; res.looked++;   // (no face twice, the second brightened: a dark or hair-covered face isn't a back)
      }
    } catch (e) { console.warn("facing check:", e); return res; }
    // stretches inside a shot where the body's belief holds; turned round where the face plainly disagrees
    for (let a = 0; a < n;) {
      if (!belief[a]) { a++; continue; }
      let b = a;
      // (through frames where they weren't found, or a moment side on of up to 3 frames: one stretch, not several
      // too short to say anything)
      for (;;) {
        let c = b + 1, side = 0;
        while (c < n && shot[c] === shot[a] && tr.f[c] && !belief[c] && side < 4) { c++; side++; }
        if (c < n && shot[c] === shot[a] && (belief[c] === belief[a] || !tr.f[c]) && side <= 3) {
          if (!tr.f[c]) { let e = c; while (e < n && !tr.f[e] && shot[e] === shot[a]) e++; if ((e - c) * step > 1) break; }   // (not across a long absence)
          b = c;
        } else break;
      }
      const looks = saw.slice(a, b + 1).filter(Boolean), against = looks.filter(x => x === (belief[a] === "front" ? "noface" : "face")).length;
      const found = tr.f.slice(a, b + 1).filter(Boolean).length;
      if (found * step >= 0.6 && looks.length >= 3 && against >= 0.75 * looks.length) {   // (0.6 s of them actually seen; three looks in four)
        for (let f = a; f <= b; f++) {
          const p = tr.f[f];
          if (!p?.w || !p.img) continue;
          tr.f[f] = {...p, w: p.w.map((_, i) => { const q = p.w[MIRROR_PT[i]]; return [q[0], q[1], -q[2], q[3]]; }), img: p.img.map((_, i) => p.img[MIRROR_PT[i]]), turned: true};
          res.turned++;
        }
        res.stretches++;
      }
      a = b + 1;
    }
    return res;
  }
  async function detailPass(v, track, from, step, opts, job = {off: false}) {
    const W = v.videoWidth, H = v.videoHeight, cv = document.createElement("canvas"), out = [];
    cv.width = cv.height = 256;
    const g = cv.getContext("2d", {willReadFrequently: true});
    const crop = (cx, cy, side, bright = false) => { g.filter = bright ? "brightness(1.9) contrast(1.15)" : "none"; g.fillStyle = "#000"; g.fillRect(0, 0, 256, 256); g.drawImage(v, cx - side / 2, cy - side / 2, side, side, 0, 0, 256, 256); g.filter = "none"; };
    // (0.61 measuring: opts.tries, the looks taken at each hand and the face, in order, until one finds it:
    // {side: the square's size in hand spans (or eye spans), at: "pts" (the body's hand points) or "arm" (along the
    // forearm past the wrist), bright: brightened})
    // (0.61, measured on four clips: two looks along the forearm find 5-10 points more hands, and what they find sits
    // as close to the frames round it as the first looks' finds do; brightened looks and a wider face square added
    // almost nothing, so they're left out)
    const handTries = opts.handTries || [{side: 3.4, at: "pts"}, {side: 5.8, at: "pts"}, {side: 4, at: "arm"}, {side: 6.5, at: "arm"}];
    const faceTries = opts.faceTries || [{side: 2.6}];
    let hm = null, fm = null;
    try {
      if (opts.hands) hm = await handModel();
      if (opts.face) fm = await faceMoveModel();
      for (let k = 0; k < track.f.length; k++) {
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
        if (job.off) return null;
        const p = track.f[k], row = {l: null, r: null, face: null};
        out.push(row);
        if (!p?.img?.length) continue;
        await seekTo(v, from + k * step);
        const px = i => [p.img[i][0] * W, p.img[i][1] * H];
        if (hm) for (const [s, wr, ix, pk] of [["l", 15, 19, 17], ["r", 16, 20, 18]]) {
          const a = px(wr), b = px(ix), c = px(pk), d = Math.hypot(b[0] - a[0], b[1] - a[1]);
          const el = px(s === "l" ? 13 : 14), fa = Math.hypot(a[0] - el[0], a[1] - el[1]);
          // a second, wider look when the first square misses (the body's hand points can lag a fast hand)
          for (const t of handTries) {
            if (t.at === "arm" && fa <= 4) continue;   // (no forearm to look along)
            const arm = t.at === "arm", hs = arm ? Math.max(d, 0.35 * fa) : d;   // (along the forearm: a hand is about a third of it)
            const cx = arm ? a[0] + (a[0] - el[0]) * 0.3 : (a[0] + b[0] + c[0]) / 3, cy = arm ? a[1] + (a[1] - el[1]) * 0.3 : (a[1] + b[1] + c[1]) / 3;
            const side = Math.max(t.side > 4 ? 96 : 48, t.side * hs);
            crop(cx, cy, side, !!t.bright);
            const r = hm.detect(cv);
            // (the hand whose wrist is nearest the body's wrist point: the other hand may be in the square too)
            let best = -1, bd = Infinity;
            (r.landmarks || []).forEach((L, n) => { const wx = cx - side / 2 + L[0].x * side, wy = cy - side / 2 + L[0].y * side, dd = Math.hypot(wx - a[0], wy - a[1]); if (dd < bd) { bd = dd; best = n; } });
            // (a look along the forearm is wider, so its wrist must still be near the body's: the other hand, in a clap, isn't)
            const near = arm ? Math.min(side * 0.6, Math.max(2 * d, 0.5 * fa)) : Math.max(side * 0.6, 2 * d);
            if (best >= 0 && bd < near && r.worldLandmarks?.[best]) {
              const H = r.worldLandmarks[best].map(q => [q.x, q.y, q.z]);
              row[s] = M.fingerAngles(H); row[s + "Try"] = handTries.indexOf(t);
              // (0.87) the palm as the hand reader sees it, from the wrist to the index and little-finger knuckles, in
              // the same axes as the body points (across, down, away): for the wrist's turn (palmFromHand)
              row[s + "Palm"] = [M.sub(H[5], H[0]), M.sub(H[17], H[0])].map(v => v.map(c => +c.toFixed(4)));
              break;
            }
          }
        }
        if (fm) {
          const e1 = px(7), e2 = px(8), n0 = px(0);
          let r = null, bs = null;
          for (const t of faceTries) {
            const side = Math.max(48, t.side * Math.hypot(e1[0] - e2[0], e1[1] - e2[1]));
            crop((e1[0] + e2[0] + n0[0]) / 3, (e1[1] + e2[1] + n0[1]) / 3, side, !!t.bright);
            r = fm.detect(cv); bs = r.faceBlendshapes?.[0]?.categories;
            if (bs) { row.faceTry = faceTries.indexOf(t); break; }
          }
          if (bs) row.face = faceFrom(Object.fromEntries(bs.map(c2 => [c2.categoryName, c2.score])));
          // (0.30) the head's turn: the face model's own (its matrix turns its face, +z out of the face, +x to the
          // person's left, in the camera's terms, y up), put in the body model's terms (y down, z away)
          const mt = r?.facialTransformationMatrixes?.[0]?.data;
          if (mt && mt.length === 16) row.head = [mt[8], -mt[9], -mt[10], mt[0], -mt[1], -mt[2]];   // (ahead, then their left: the matrix's third and first columns)
        }
        job.tick?.(k + 1, track.f.length);
      }
    } finally { hm?.close(); fm?.close(); }
    // smoothed over the clip, gaps filled: each number its own series
    const series = (get, set) => {
      const vals = out.map((_, f) => get(f)), has = vals.map((x, f) => x !== null && x !== undefined && isFinite(x) ? f : -1).filter(f => f >= 0);
      if (!has.length) return false;
      const filled = vals.map((x, f) => { if (x !== null && x !== undefined && isFinite(x)) return x; const b = has.findIndex(h => h > f), hi = b < 0 ? has.at(-1) : has[b], lo = b <= 0 ? (b < 0 ? hi : has[0]) : has[b - 1]; return hi === lo ? vals[hi] : vals[lo] + (vals[hi] - vals[lo]) * (f - lo) / (hi - lo); });
      filled.forEach((_, f) => { let sw = 0, sv = 0; for (let k = -2; k <= 2; k++) { const x = filled[f + k]; if (x === undefined) continue; const w = 3 - Math.abs(k); sv += w * x; sw += w; } set(f, sv / sw); });
      return true;
    };
    const res = out.map(() => ({l: null, r: null, face: null}));
    for (const s of ["l", "r"]) for (const [fing, bones] of Object.entries(M.FINGER_BONES)) bones.forEach((_, j) => {
      series(f => out[f][s]?.[fing]?.[j], (f, val) => { const h = res[f][s] ||= {thumb: [0, 0, 0], index: [0, 0], mid: [0, 0], pinky: [0, 0]}; h[fing][j] = val; });
    });
    for (const n of FACE_CHANNELS) series(f => out[f].face?.[n], (f, val) => { (res[f].face ||= {})[n] = val; });
    for (let j = 0; j < 6; j++) series(f => out[f].head?.[j], (f, val) => { (res[f].head ||= [0, 0, 0, 0, 0, 0])[j] = val; });   // (0.30: the head's turn, smoothed and filled)
    res.forEach((r, f) => { r.headSeen = !!(out[f].head || out[f - 1]?.head || out[f + 1]?.head); });   // (where the face itself was seen, or a frame from it)
    // (0.87) where each hand itself was found (the fingers are filled in between), and its palm, smoothed as the rest,
    // only at the frames found and the two either side of them (elsewhere the body reader's hand points turn the wrist)
    for (const s of ["l", "r"]) {
      res.forEach((r, f) => { r[s + "Seen"] = !!out[f][s]; });
      const near = f => [-2, -1, 0, 1, 2].some(o => out[f + o]?.[s + "Palm"]);
      for (const [v, c] of [[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]]) series(f => out[f][s + "Palm"]?.[v]?.[c], (f, val) => { if (near(f)) ((res[f][s + "Palm"] ||= [[0, 0, 0], [0, 0, 0]])[v][c] = val); });
    }
    res.handsSeen = opts.hands ? ["l", "r"].map(s => out.filter(r => r[s]).length / Math.max(1, out.length)) : null;
    res.faceSeen = opts.face ? out.filter(r => r.face).length / Math.max(1, out.length) : null;
    if (opts.raw) res.raw = out;   // (0.61 measuring: each frame's own finding, before smoothing and filling)
    return res;
  }
  // (0.26) the measuring harness: a video clip copied onto Sim i exactly as the dialog does it (people found and
  // followed, the longest-seen person used), with the accuracy report and how long each part took; for the test pages
  // and scratch runs, never shown to players
  async function captureBench(url, i, from = 0, dur = 4, opts = {hands: true, face: false}) {
    const a = act(i);
    if (!a?.sk && !opts.detailVariants) throw new Error("no Sim to copy onto");
    if (opts.helperId) return helperBench(a, url, from, dur, opts);
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = url;
    await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
    const step = 1 / MOTION_FPS, n = Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor(dur / step) + 1)), t0 = performance.now();
    const cutFrames = (opts.cuts || []).filter(c => c > from && c < from + dur).map(c => Math.ceil((c - from) / step - 1e-6));   // (0.29: cuts, in seconds into the video)
    // (0.57: opts.pins [{t seconds into the part, x, y, who}]: clicks, placed as Pick who to follow places them)
    const pinK = t => { const x = t / step, k = Math.max(0, Math.min(n - 1, Math.round(x))); return cutFrames.includes(k) && x < k - 1e-6 ? k - 1 : k; };   // (a click before a cut stays in its own shot)
    const pins = (opts.pins || []).map(p => ({who: p.who || 0, k: pinK(p.t), x: p.x, y: p.y}));
    const frames = await bodyPoints(v, from, n, step, {off: false, tick() {}}, cutFrames, !!opts.cuts, pins);
    const t1 = performance.now(), tracks = follow(frames);
    if (!tracks.length) throw new Error("no one was found");
    tracks.forEach(t => { t.aspect = frames.vw / frames.vh; t.cuts = frames.cuts; t.stillCamera = stillCamera(frames, t); });
    // (0.57: opts.lead {t seconds into the part, x, y 0-1}: the person whose hips are nearest that point then, as a
    // click picks them; else the one seen longest)
    const off = p => { const L = opts.lead, im = p.f[Math.max(0, Math.min(n - 1, Math.round(L.t / step)))]?.img; return im ? Math.hypot((im[23][0] + im[24][0]) / 2 - L.x, (im[23][1] + im[24][1]) / 2 - L.y) : 9; };
    const lead = (pins.length && tracks.find(t => t.pick === Math.min(...pins.map(p => p.who)))) || (opts.lead ? tracks.slice().sort((x, y) => off(x) - off(y))[0] : tracks.slice().sort((x, y) => y.f.filter(Boolean).length - x.f.filter(Boolean).length)[0]);
    const looked = {...lead, f: lead.f.slice()};   // (0.58: on a copy, as the dialog does: track stays the pose model's own)
    const t1a = performance.now(), second = opts.second === false || !CAPTURE.second ? null : await secondLook(v, looked, from, step);
    const t1f = performance.now(), facing = CAPTURE.facing ? await facingCheck(v, looked, from, step) : null;   // (0.59)
    if (opts.detailVariants) {   // (0.61 measuring: the hands and face found with each set of looks, on the same track)
      const res = [];
      for (const dv of opts.detailVariants) { const t = performance.now(), d = await detailPass(v, looked, from, step, {hands: true, face: true, raw: true, ...dv}); res.push({name: dv.name, secs: (performance.now() - t) / 1000, raw: d.raw, track: looked.f.map(p => p ? {img: p.img} : null)}); }
      v.removeAttribute("src"); v.load();
      return {variants: res, frames: n, seen: looked.f.filter(Boolean).length / n};
    }
    const t1b = performance.now(), detail = opts.hands || opts.face ? await detailPass(v, looked, from, step, opts) : null, t1c = performance.now();
    const ct = cleanTrack(looked);
    if (opts.style === "game" && CAPTURE.match) ct.lib = await danceLib(a);   // (0.91)
    // (1.00 measuring: opts.pair, a second Sim, copies the person dancing nearest the first onto them, the two
    // copied together as copyTogether does; gives motion2)
    let m, m2 = null;
    const other = opts.pair === undefined ? null : tracks.filter(t => t !== lead && t.f.filter(Boolean).length > n / 3).map(t => [t, apartOf(lead, t) ?? 99]).sort((x, y) => x[1] - y[1])[0]?.[0];
    if (other && act(opts.pair)?.sk) {
      const b = act(opts.pair), looked2 = {...other, f: other.f.slice()};
      if (opts.second !== false && CAPTURE.second) await secondLook(v, looked2, from, step);
      if (CAPTURE.facing) await facingCheck(v, looked2, from, step);
      const detail2 = opts.hands || opts.face ? await detailPass(v, looked2, from, step, opts) : null, ct2 = cleanTrack(looked2);
      if (opts.style === "game" && CAPTURE.match) ct2.lib = await danceLib(b);
      [m, m2] = await copyTogether([{pts: ct, track: looked, make: p => motionFrom(a, p, true, false, false, detail, null, opts.style || "")},
                              {pts: ct2, track: looked2, make: p => motionFrom(b, p, true, false, false, detail2, null, opts.style || "")}]);
    } else m = motionFrom(a, ct, true, false, false, detail, null, opts.style || "");
    const t2 = performance.now();
    v.removeAttribute("src"); v.load();
    return {report: m.report, people: tracks.length, seen: lead.f.filter(Boolean).length / n, frames: n,
            secTrack: (t1 - t0) / 1000, secSecond: (t1f - t1a) / 1000, secFacing: (t1b - t1f) / 1000, secDetail: (t1c - t1b) / 1000, secRetarget: (t2 - t1c) / 1000, motion: m, motion2: m2, apart: other ? apartOf(lead, other) : null, track: lead, looked, tracks, detail, second, facing};
  }
  // (0.60) the same through the capture helper (GVHMR on the graphics card), as the dialog's Use the capture helper
  // does it: opts.helperId (a kept video's id), opts.still (the camera stood still), opts.pins and opts.cuts (as above:
  // seconds into the part, and into the video). For the Golden run's comparison of the two.
  async function helperBench(a, url, from, dur, opts) {
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = url;
    await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
    const step = 1 / MOTION_FPS, to = from + dur, t0 = performance.now();
    const pins = (opts.pins || []).filter(p => (p.who || 0) === Math.min(...opts.pins.map(q => q.who || 0))).map(p => ({t: Math.round(p.t * 1000) / 1000, x: p.x, y: p.y}));
    const cutsIn = (opts.cuts || []).filter(c => c > from && c < to).map(c => Math.round((c - from) * 1000) / 1000);
    const st = await api("/api/studio/helper/start", {id: opts.helperId, from, length: dur, still: !!opts.still, ...(pins.length ? {picks: pins, cuts: cutsIn} : {})});
    let res = null;
    for (;;) {
      await new Promise(r => setTimeout(r, 1000));
      const s2 = await api(`/api/studio/helper/status?job=${encodeURIComponent(st.job)}`);
      if (s2.state === "error") throw new Error("the capture helper: " + (s2.error || "it stopped"));
      if (s2.state === "done") { res = s2.result; break; }
      if (performance.now() - t0 > 30 * 60000) { api("/api/studio/helper/cancel", {job: st.job}).catch(() => {}); throw new Error("the capture helper took over 30 minutes"); }
    }
    const n = Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor(dur / step + 1e-6) + 1));
    const pick = k => res.frames[Math.min(res.frames.length - 1, Math.round(k * step * res.fps))];
    const f = Array.from({length: n}, (_, k) => { const r2 = pick(k); return {w: r2.w, img: r2.img || null, id: 0}; });
    const cutSet = new Set((opts.cuts || []).filter(c => c > from && c < from + (n - 1) * step).map(c => Math.ceil((c - from) / step - 1e-6)).filter(k => k > 0 && k < n));
    const tr = {f, seen: 1, aspect: v.videoWidth / v.videoHeight, cuts: cutSet, stillCamera: !!opts.still, metric: true, helper: true, root: Array.from({length: n}, (_, k) => pick(k).root)};
    const t1 = performance.now(), m = motionFrom(a, cleanTrack(tr), true, false, false, null, null, opts.style || ""), t2 = performance.now();
    v.removeAttribute("src"); v.load();
    return {report: m.report, people: 1, seen: 1, frames: n, secTrack: (t1 - t0) / 1000, secSecond: 0, secFacing: 0, secDetail: 0, secRetarget: (t2 - t1) / 1000, motion: m, track: tr, looked: tr, tracks: [tr], detail: null, second: null, facing: null};
  }
  // (0.26) each Sim's last copy's accuracy (kept while the page is open, not saved with the scene)
  const MOTION_REPORTS = new Map();
  const reportHead = r => !r || r.err3 === null ? "" : `On average each joint is ${(r.err3 * 100).toFixed(1)} cm from the video's.`;
  const reportLine = (r, free) => !r || r.err3 === null ? "" : `Across the picture it's ${(r.err2 * 100).toFixed(1)} cm. `
    + (free ? "" : `${r.limits ? r.limits.toFixed(1) + " joints a frame were held at their limits" : "No joints needed holding at their limits"}. `)
    + `${r.hits ? Math.round(r.hits * 100) + "% of frames had a limb through the body" : "No limbs passed through the body"}. `
    + `Planted feet slid ${(r.slide * 100).toFixed(1)} cm a frame, and joints shook ${(r.jitter * 100).toFixed(1)} cm.`
    // (0.28) how much of the clip the closer pass could see: the rest is filled in from the frames either side
    + (r.hands ? ` Their left hand was clear in ${Math.round(r.hands[0] * 100)}% of frames and their right in ${Math.round(r.hands[1] * 100)}%.` : "")
    + (r.face !== null && r.face !== undefined ? ` Their face was clear in ${Math.round(r.face * 100)}%.` : "")
    + (r.hands || (r.face !== null && r.face !== undefined) ? " Frames in between are filled from the ones either side." : "")
    // (0.29) limbs out of the picture: held steady rather than guessed
    + (r.unseenLegs >= 0.05 ? ` Their legs were out of view in ${Math.round(r.unseenLegs * 100)}% of it, so the Sim's legs stay as last seen, easing to standing.` : "")
    + (r.unseenArms >= 0.05 ? ` An arm was out of view in ${Math.round(r.unseenArms * 100)}% of it and is held as last seen.` : "");
  // a Sim as their copied movement has them at this moment of the timeline (before it starts: as posed; after it
  // ends: its last frame). sk is a copy, changed in place.
  // (0.34) a Sim's movements, one after another: the first, then the more after it. Each starts where the last ended;
  // for its first JOIN seconds it eases from the last one's final pose into its own along a cosine S-curve, so one
  // move flows into the next. (1.05) Two movements copied in the Sims' style join as the game fades one clip into the
  // next instead (Part 2: M.fadeMs, 233 ms or half the shorter, a straight-line weight centred on the join); the
  // cosine was thought to be the game's, but the game's fade is a straight line.
  const JOIN = 0.4;
  const gameJoin = (list, k) => k > 0 && list[k].style === "game" && list[k - 1].style === "game"
    ? Math.min(M.fadeMs((moveEnd(list[k - 1]) - list[k - 1].at) * 1000), M.fadeMs((moveEnd(list[k]) - list[k].at) * 1000)) / 1000 : 0;
  const copiedMoves = r => [r?.motion, ...(r?.more || [])].filter(Boolean);
  const moveEnd = m => m.at + (m.lift.length - 1) / m.fps;
  function moved(a, sk, at) {
    const list = copiedMoves(a.rec);
    if (!list.length || !sk || at < list[0].at) return sk;
    let k = list.length - 1;
    while (k > 0 && at < list[k].at) k--;
    // (1.05: a Sims-style join starts half its fade before the next movement, which holds its first frame till then)
    if (k + 1 < list.length && gameJoin(list, k + 1) && at > list[k + 1].at - gameJoin(list, k + 1) / 2) k++;
    const G = gameJoin(list, k);
    if (G ? Math.abs(at - list[k].at) < G / 2 : k > 0 && at - list[k].at < JOIN) {   // (the join: from the last one's final pose into this one)
      const A = movedOne(list[k - 1], M.copySk(sk), at), B = movedOne(list[k], M.copySk(sk), Math.max(at, list[k].at));
      const w = G ? 0.5 + (at - list[k].at) / G : 0.5 - 0.5 * Math.cos(Math.PI * (at - list[k].at) / JOIN);
      for (let i = 0; i < sk.q.length; i++) { sk.q[i] = M.slerp(A.q[i], B.q[i], w); const s = Math.hypot(...sk.q[i]) || 1; sk.q[i] = sk.q[i].map(c => c / s); }
      for (let i = 0; i < sk.t.length; i++) sk.t[i] = A.t[i].map((c, j) => c + (B.t[i][j] - c) * w);
      return sk;
    }
    return movedOne(list[k], sk, at);
  }
  function movedOne(m, sk, at) {
    if (!m || !sk || at < m.at) return sk;
    const n = m.lift.length, f = Math.min(n - 1, (at - m.at) * m.fps), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, B = m.bones.length;
    // (0.30) a smooth curve through the frames (Catmull-Rom, through each frame and the ones either side), not a
    // straight line from one to the next: 15 frames a second played at 60 changed speed at every frame, which looked
    // mechanical
    // (0.55) a cut: the new shot from its first frame, and no curve reaching across it
    const C = m.cuts;
    if (C && f1 > f0 && C.includes(f1)) return movedOne({...m, cuts: null}, sk, m.at + f0 / m.fps);
    const fm = C?.includes(f0) ? f0 : Math.max(0, f0 - 1), f2 = C?.includes(f1 + 1) ? f1 : Math.min(n - 1, f1 + 1), w2 = w * w, w3 = w2 * w;
    const cr = (p0, p1, p2, p3) => 0.5 * (2 * p1 + (p2 - p0) * w + (2 * p0 - 5 * p1 + 4 * p2 - p3) * w2 + (3 * p1 - p0 - 3 * p2 + p3) * w3);
    const qa = (fr, b) => { const o = (fr * B + b) * 4; return [m.q[o] / 1e4, m.q[o + 1] / 1e4, m.q[o + 2] / 1e4, m.q[o + 3] / 1e4]; };
    m.bones.forEach((nm, b) => {
      const i = sk.at[nm];
      if (i === undefined) return;
      const Q = [qa(fm, b), qa(f0, b), qa(f1, b), qa(f2, b)];
      for (let k = 1; k < 4; k++) if (Q[k][0] * Q[k - 1][0] + Q[k][1] * Q[k - 1][1] + Q[k][2] * Q[k - 1][2] + Q[k][3] * Q[k - 1][3] < 0) Q[k] = Q[k].map(c => -c);   // (the same way round, so the curve doesn't take the long way)
      const r = [0, 1, 2, 3].map(c => cr(Q[0][c], Q[1][c], Q[2][c], Q[3][c])), s = Math.hypot(...r) || 1;
      sk.q[i] = r.map(c => c / s);
    });
    const curve = arr => cr(arr[fm], arr[f0], arr[f1], arr[f2]);
    const pi = M.bodyRoot(sk);   // (0.27: the whole body, not the legs alone)
    if (pi !== undefined) {
      const lift = curve(m.lift) / 1000, turn = curve(m.turn) / 1000;
      const pp = sk.parent[pi], W = M.world(sk);
      // (0.27) travel across the floor, when planted feet carried the body
      const gx = m.x ? curve(m.x) / 1000 : 0, gy = m.y ? curve(m.y) / 1000 : 0;
      if (lift || gx || gy) sk.t[pi] = M.add(sk.t[pi], M.qrot(pp < 0 ? [0, 0, 0, 1] : M.conj(W[pp].q), [gx, gy, lift]));
      if (turn) M.turnWorld(sk, pi, [0, 0, 1], turn);
    }
    return sk;
  }
  // ---- (0.54) Smooth and fix: a pass over a finished copied movement, run by hand, without tracking it again.
  // Each step can be left out: turns-around undone (a jump of more than 2 rad in a frame, where the hips' left and
  // right swapped, is taken off), spikes removed and the movement smoothed (Hampel, then Savitzky-Golay, order 2),
  // stillness held (where everything barely moves for 0.4 s or more, held at its average, eased in and out), the floor
  // (the lowest part of the body, feet, knees, hips, hands, back or head, never under it, and put on it when they're
  // low: sitting, kneeling, lying), planted feet locked (a foot on the floor that barely moves stays where it was put
  // down, the body carried instead, with no creeping), and joints kept within a body's range. "Stay on the spot" takes
  // the travel out. Measured before and after: jitter, feet sliding, frames under the floor, turns-around.
  // (bone, how far its joint sits above whatever it rests on, for an adult: toes and feet are measured from the Sim's
  // own standing pose instead, and the rest scaled by their hip height, so a child's or a toddler's feet are on the floor too)
  const FIX_PARTS = [["l_toe", 0], ["r_toe", 0], ["l_foot", 0.07], ["r_foot", 0.07], ["l_calf", 0.06], ["r_calf", 0.06], ["pelvis", 0.1],
                     ["l_hand", 0.03], ["r_hand", 0.03], ["spine1", 0.12], ["spine2", 0.12], ["head", 0.1]];
  const fixParts = base => {
    const W = M.world(base), z = b => W[base.at[b]].t[2], feet = ["l_toe", "r_toe"].filter(b => base.at[b] !== undefined);
    const floor = feet.length ? Math.min(...feet.map(z)) : 0, k = base.at.pelvis !== undefined ? Math.max(0.3, Math.min(1.5, (z("pelvis") - floor) / 1.11)) : 1;
    return {floor, parts: FIX_PARTS.filter(([b]) => base.at[b] !== undefined).map(([b, r]) => [b, /_(toe|foot)$/.test(b) ? Math.max(0, z(b) - floor) : r * k])};
  };
  const sgWeights = (half, order = 2) => {   // (Savitzky-Golay smoothing weights for the middle of a window, by least squares)
    const n = 2 * half + 1, A = [];
    for (let i = -half; i <= half; i++) A.push(Array.from({length: order + 1}, (_, p) => i ** p));
    const AtA = Array.from({length: order + 1}, (_, r) => Array.from({length: order + 1}, (_, c) => A.reduce((t, row) => t + row[r] * row[c], 0)));
    const inv = (m => {   // (small matrix inverse, Gauss-Jordan)
      const k = m.length, a = m.map((row, r) => [...row, ...Array.from({length: k}, (_, c) => +(r === c))]);
      for (let c = 0; c < k; c++) { let p = c; for (let r = c + 1; r < k; r++) if (Math.abs(a[r][c]) > Math.abs(a[p][c])) p = r; [a[c], a[p]] = [a[p], a[c]]; const d = a[c][c]; for (let j = 0; j < 2 * k; j++) a[c][j] /= d; for (let r = 0; r < k; r++) if (r !== c) { const f = a[r][c]; for (let j = 0; j < 2 * k; j++) a[r][j] -= f * a[c][j]; } }
      return a.map(row => row.slice(k));
    })(AtA);
    return Array.from({length: n}, (_, i) => inv[0].reduce((t, v, p) => t + v * A[i][p], 0));
  };
  const smoothSeries = (xs, half, spikes = true) => {   // (spikes taken out, then smoothed; the ends kept by mirroring)
    const n = xs.length, h = Math.max(1, half);
    if (n < 5) return xs.slice();
    const y = xs.slice();
    if (spikes) for (let f = 0; f < n; f++) {   // (Hampel: a value far from the median round it, by three times their spread, is the median)
      const win = xs.slice(Math.max(0, f - 3), f + 4).sort((a, b) => a - b), med = win[win.length >> 1];
      const mad = win.map(v => Math.abs(v - med)).sort((a, b) => a - b)[win.length >> 1] * 1.4826;
      if (Math.abs(xs[f] - med) > 3 * Math.max(mad, 1e-9) && Math.abs(xs[f] - med) > 1e-6) y[f] = med;
    }
    const w = sgWeights(Math.min(h, (n - 1) >> 1)), H = (w.length - 1) / 2, at = f => y[f < 0 ? -f : f >= n ? 2 * (n - 1) - f : f];
    return y.map((_, f) => w.reduce((t, c, j) => t + c * at(f + j - H), 0));
  };
  function fixMetrics(a, m) {   // ({jitter mm, slide cm/s of planted feet, under frames, flips})
    const n = m.lift.length, P = [], base = a.start0 || a.sk, {floor: floorRest, parts} = fixParts(base);
    for (let f = 0; f < n; f++) { const sk = movedOne({...m, at: 0}, M.copySk(base), f / m.fps), W = M.world(sk); P.push(Object.fromEntries(parts.map(([b, r]) => [b, [W[sk.at[b]].t, r]]))); }
    let jit = 0, jn = 0, slide = 0, sn = 0, under = 0, flips = 0;
    for (let f = 1; f + 1 < n; f++) if (!m.cuts?.includes(f) && !m.cuts?.includes(f + 1)) for (const b of ["l_hand", "r_hand", "l_foot", "r_foot", "head"]) {
      const p0 = P[f - 1][b]?.[0], p1 = P[f][b]?.[0], p2 = P[f + 1][b]?.[0];
      if (p0 && p1 && p2) { jit += Math.hypot(p2[0] - 2 * p1[0] + p0[0], p2[1] - 2 * p1[1] + p0[1], p2[2] - 2 * p1[2] + p0[2]); jn++; }
    }
    // (a planted foot: on the floor and still against the body, its turn taken off, so a step that brushes the floor
    // isn't counted, and a foot a spin turns on is)
    const onBody = (f, p) => { const h = -m.turn[f] / 1000, c = Math.cos(h), sn2 = Math.sin(h), d = M.sub(p, P[f].pelvis?.[0] || [0, 0, 0]); return [c * d[0] - sn2 * d[1], sn2 * d[0] + c * d[1]]; };
    for (let f = 1; f < n; f++) for (const b of ["l_toe", "r_toe"]) {
      const p0 = P[f - 1][b]?.[0], p1 = P[f][b]?.[0];
      if (!p0 || !p1 || p1[2] - floorRest >= 0.03 || p0[2] - floorRest >= 0.03) continue;
      const r0 = onBody(f - 1, p0), r1 = onBody(f, p1);
      if (Math.hypot(r1[0] - r0[0], r1[1] - r0[1]) * m.fps < 0.35) { slide += Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * m.fps; sn++; }
    }
    for (let f = 0; f < n; f++) if (Math.min(...Object.values(P[f]).map(([p, r]) => p[2] - r)) < floorRest - 0.02) under++;
    for (let f = 1; f < n; f++) if (Math.abs(m.turn[f] - m.turn[f - 1]) > 2000 && !m.cuts?.includes(f)) flips++;   // (0.55: a cut to a new angle may turn them)
    return {jitter: jn ? 1000 * jit / jn : 0, slide: sn ? 100 * slide / sn : 0, under, flips};
  }
  function smoothFix(a, m0, o) {
    const n = m0.lift.length, B = m0.bones.length, fps = m0.fps, base = a.start0 || a.sk;
    const m = {...m0, q: m0.q.slice(), lift: m0.lift.slice(), turn: m0.turn.slice(), ...(m0.x ? {x: m0.x.slice(), y: m0.y.slice()} : {})};
    const half = {light: 2, normal: 3, strong: 5}[o.smooth] || 0;
    if (o.flips) {   // (turns-around: more than 2 rad in one frame is no person's turn; whole half-turns taken off)
      let off = 0;
      const t = m.turn.slice();
      for (let f = 1; f < n; f++) { const d = t[f] - t[f - 1]; if (Math.abs(d) > 2000 && !m.cuts?.includes(f)) off -= Math.round(d / 3141.59) * 3141.59; m.turn[f] = t[f] + off; }
    }
    if (o.stay) { delete m.x; delete m.y; }
    if (half) {
      for (const k of ["lift", "x", "y"]) if (m[k]) m[k] = smoothSeries(m[k], half);
      const edges = [0, ...(m.cuts || []), n];   // (0.55: the turn smoothed shot by shot, so a cut's change stays at the cut)
      m.turn = edges.slice(1).flatMap((e, k) => smoothSeries(m.turn.slice(edges[k], e), half));
      for (let b = 0; b < B; b++) {   // (each bone's turn: the same way round frame to frame, smoothed, made whole again)
        const Q = Array.from({length: n}, (_, f) => [0, 1, 2, 3].map(c => m.q[(f * B + b) * 4 + c]));
        for (let f = 1; f < n; f++) if (Q[f].reduce((t, c, j) => t + c * Q[f - 1][j], 0) < 0) Q[f] = Q[f].map(c => -c);
        const S2 = [0, 1, 2, 3].map(c => smoothSeries(Q.map(q => q[c]), half));
        for (let f = 0; f < n; f++) { const q = S2.map(s => s[f]), l = Math.hypot(...q) || 1; for (let c = 0; c < 4; c++) m.q[(f * B + b) * 4 + c] = q[c] / l * 1e4; }
      }
    }
    if (o.still) {   // (where everything barely moves for 0.4 s or more: held at its average, eased in and out)
      const move = new Array(n).fill(0);
      for (let f = 1; f < n; f++) {
        let ang = 0;
        for (let b = 0; b < B; b++) { const o4 = b * 4, A = (f - 1) * B * 4 + o4, C = f * B * 4 + o4; ang += 2 * Math.acos(Math.min(1, Math.abs((m.q[A] * m.q[C] + m.q[A + 1] * m.q[C + 1] + m.q[A + 2] * m.q[C + 2] + m.q[A + 3] * m.q[C + 3]) / 1e8))); }
        const tr = Math.hypot((m.x?.[f] ?? 0) - (m.x?.[f - 1] ?? 0), (m.y?.[f] ?? 0) - (m.y?.[f - 1] ?? 0), m.lift[f] - m.lift[f - 1]) / 1000;
        move[f] = (ang / B) * fps * 0.3 + tr * fps + Math.abs(m.turn[f] - m.turn[f - 1]) / 1000 * fps * 0.3;   // (a mix of the joints' and the body's speed)
      }
      const quiet = move.map(v => v < 0.06), runs = [];
      for (let f = 0; f < n;) { if (!quiet[f]) { f++; continue; } let e = f; while (e < n && quiet[e]) e++; if (e - f >= Math.round(0.4 * fps)) runs.push([f, e]); f = e; }
      for (const [s, e] of runs) {
        const ease = f => Math.min(1, (f - s + 1) / 3, (e - f) / 3), avg = arr => arr.slice(s, e).reduce((t, v) => t + v, 0) / (e - s);
        for (const k of ["lift", "turn", "x", "y"]) if (m[k]) { const v = avg(m[k]); for (let f = s; f < e; f++) m[k][f] += (v - m[k][f]) * ease(f); }
        for (let b = 0; b < B; b++) {
          const mean = [0, 0, 0, 0], ref = [0, 1, 2, 3].map(c => m.q[(s * B + b) * 4 + c]);
          for (let f = s; f < e; f++) { const q = [0, 1, 2, 3].map(c => m.q[(f * B + b) * 4 + c]), sg = q.reduce((t, c, j) => t + c * ref[j], 0) < 0 ? -1 : 1; q.forEach((c, j) => { mean[j] += sg * c; }); }
          const l = Math.hypot(...mean) || 1;
          for (let f = s; f < e; f++) { const q = [0, 1, 2, 3].map(c => m.q[(f * B + b) * 4 + c] / 1e4), w = ease(f), out = M.slerp(q, mean.map(c => c / l), w), l2 = Math.hypot(...out) || 1; for (let c = 0; c < 4; c++) m.q[(f * B + b) * 4 + c] = out[c] / l2 * 1e4; }
        }
      }
    }
    if (o.limits && !S.scene.free && a.start0) {   // (joints within a body's range)
      for (let f = 0; f < n; f++) {
        const sk = movedOne({...m, at: 0}, M.copySk(base), f / fps);
        if (!M.clampPose(sk, a.start0)) continue;
        const root = M.bodyRoot(sk);   // (left alone: movedOne has already turned it by the movement's own turn)
        m.bones.forEach((nm, b) => { const i = sk.at[nm]; if (i !== undefined && i !== root) for (let c = 0; c < 4; c++) m.q[(f * B + b) * 4 + c] = sk.q[i][c] * 1e4; });
      }
    }
    const rest = M.world(base), {floor: floorRest, parts} = fixParts(base);
    const hip0 = base.at.pelvis !== undefined ? rest[base.at.pelvis].t[2] - floorRest : 1;
    const posAt = f => { const sk = movedOne({...m, at: 0}, M.copySk(base), f / fps), W = M.world(sk); return Object.fromEntries(parts.map(([b, r]) => [b, [W[sk.at[b]].t, r]])); };
    if (o.floor) {   // (never under the floor; on it when low)
      const lift = new Array(n).fill(0);
      for (let f = 0; f < n; f++) {
        const P = posAt(f), low = Math.min(...Object.values(P).map(([p, r]) => p[2] - r)) - floorRest, hipH = (P.pelvis?.[0][2] ?? hip0) - floorRest;
        if (low < -0.01) lift[f] = -low;
        else if (low > 0.01 && (hipH < 0.7 * hip0 || low < 0.06)) lift[f] = -low;   // (low down, or only just off the floor: on it; higher up, a jump is left alone)
      }
      // (smoothed so it eases in and out, but never less than each frame needs: a short dip is still lifted out, and
      // the first frame of a sit gets all of its lift)
      const sm = smoothSeries(lift, 2, false);
      for (let f = 0; f < n; f++) m.lift[f] = Math.max(-3000, Math.min(3000, m.lift[f] + Math.max(lift[f], sm[f]) * 1000));
    }
    const FEET = ["l_foot", "r_foot"].filter(b => base.at[b] !== undefined && LIMBS[b]?.every(n => base.at[n] !== undefined));
    if (o.feet && FEET.length) {   // (a planted foot stays where it was put down: the body carried, then the leg bent onto its spot)
      if (!o.stay && !m.x) { m.x = new Array(n).fill(0); m.y = new Array(n).fill(0); }
      const toeOf = b => b[0] + "_toe", ankle0 = Math.min(...FEET.map(b => rest[base.at[b]].t[2])) - floorRest;
      const down = (P, b) => Math.min(P[b][0][2] - floorRest - ankle0, P[toeOf(b)] ? P[toeOf(b)][0][2] - floorRest : 9) < 0.035;   // (heel or toe on the floor)
      // (whether a foot is still is judged against the body, its turn taken off: in a spin the whole body turns and
      // the foot it turns on sweeps round the hips, but it hasn't moved against them, so it stays planted and the body
      // is carried round it)
      const onBody = (P, f, p) => { const h = -m.turn[f] / 1000, c = Math.cos(h), sn = Math.sin(h), d = M.sub(p, P.pelvis?.[0] || [0, 0, 0]); return [c * d[0] - sn * d[1], sn * d[0] + c * d[1]]; };
      let ox = 0, oy = 0;
      const anchor = {}, pins = [], prev = {};
      for (let f = 0; f < n; f++) {
        if (!o.stay) { m.x[f] += ox * 1000; m.y[f] += oy * 1000; }
        const P = posAt(f), planted = [];
        pins.push({});
        for (const b of FEET) {
          const p = (P[toeOf(b)] || P[b])?.[0];   // (held at the ball of the foot, which a spin turns on)
          if (!p) continue;
          const r = onBody(P, f, p), v = prev[b] ? Math.hypot(r[0] - prev[b][0], r[1] - prev[b][1]) * fps : 0;
          prev[b] = r;
          // (planted while on the floor and still against the body; a foot dragged more than 10 cm, as in a slide, lets go)
          if (down(P, b) && (anchor[b] ? Math.hypot(r[0] - anchor[b][2], r[1] - anchor[b][3]) < 0.10 : v < 0.35)) {
            anchor[b] ||= [p[0], p[1], r[0], r[1]];
            planted.push([anchor[b][0] - p[0], anchor[b][1] - p[1]]);
            pins[f][b] = anchor[b];
          } else delete anchor[b];
        }
        if (planted.length && !o.stay) {
          const dx = planted.reduce((t, d) => t + d[0], 0) / planted.length, dy = planted.reduce((t, d) => t + d[1], 0) / planted.length;
          ox += dx; oy += dy; m.x[f] += dx * 1000; m.y[f] += dy * 1000;
        }
      }
      if (!o.stay) { m.x = smoothSeries(m.x, 1); m.y = smoothSeries(m.y, 1); }   // (only a lone jolt taken out: smoothing it more slid the feet more)
      // (then each planted foot bent onto its spot: the travel can only carry the body, not two feet apart)
      const at = Object.fromEntries(m.bones.map((nm, b) => [nm, b]));
      for (let f = 0; f < n; f++) for (const [b, A] of Object.entries(pins[f])) {
        if (LIMBS[b].some(nm => at[nm] === undefined)) continue;
        const sk = movedOne({...m, at: 0}, M.copySk(base), f / fps), W = M.world(sk), p = W[sk.at[b]].t, ti = sk.at[toeOf(b)], tp = ti !== undefined ? W[ti].t : p;
        if (Math.hypot(tp[0] - A[0], tp[1] - A[1]) < 0.004) continue;
        if (!M.reach(sk, ...LIMBS[b], [A[0] + p[0] - tp[0], A[1] + p[1] - tp[1], p[2]])) continue;
        for (const nm of LIMBS[b]) { const i = sk.at[nm], k = (f * B + at[nm]) * 4; for (let c = 0; c < 4; c++) m.q[k + c] = sk.q[i][c] * 1e4; }
      }
    }
    const ints = (arr, lim) => arr.map(v => Math.max(-lim, Math.min(lim, Math.round(v))));
    const out = {...m, q: m.q.map(v => Math.max(-1e4, Math.min(1e4, Math.round(v)))), lift: ints(m.lift, 3000), turn: ints(m.turn, 63000), ...(m.x ? {x: ints(m.x, 100000), y: ints(m.y, 100000)} : {})};
    for (let k = 0; k < out.q.length; k += 4) {   // (each turn whole again after rounding)
      const l = Math.hypot(out.q[k], out.q[k + 1], out.q[k + 2], out.q[k + 3]) || 1;
      if (Math.abs(l - 1e4) > 50) for (let c = 0; c < 4; c++) out.q[k + c] = Math.round(out.q[k + c] / l * 1e4);
    }
    return out;
  }
  function fixDialog(i) {
    const a = act(i), r = simRec(i), list = copiedMoves(r);
    if (!a?.sk || !list.length) return;
    const was = store.get("scFix", {flips: true, smooth: "normal", still: true, floor: true, feet: true, limits: true, stay: false});
    const tick = (k, t, tip) => `<label class="sc-check"${tip ? ` title="${tip}"` : ""}><input type="checkbox" data-fix="${k}"${was[k] ? " checked" : ""}> ${t}</label>`;
    dialog(`Smooth and fix ${a.sim?.first || r.name ? esc(a.sim?.first || r.name) + "'s" : "their"} movement`,
      tick("flips", "Undo sudden turns-around", "Where the video's hips seemed to swap sides")
      + field("Smoothing", `<select id="scFixSmooth"><option value="">None</option><option value="light"${was.smooth === "light" ? " selected" : ""}>Light</option><option value="normal"${was.smooth === "normal" ? " selected" : ""}>Normal</option><option value="strong"${was.smooth === "strong" ? " selected" : ""}>Strong</option></select>`)
      + tick("still", "Hold still where they stand still") + tick("floor", "Sit, kneel and lie on the floor, never through it")
      + tick("feet", "Keep planted feet where they are") + tick("limits", "Keep joints within a body's range")
      + tick("stay", "Stay on the spot (no travel)")
      + `<p class="hint" id="scFixSay" aria-live="polite">It works on the movement already copied; Undo puts it back.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scFixGo">Fix it</button></div>`, box => {
      box.querySelector("#scFixGo").onclick = async () => {
        const o = {smooth: box.querySelector("#scFixSmooth").value};
        box.querySelectorAll("[data-fix]").forEach(c => { o[c.dataset.fix] = c.checked; });
        store.set("scFix", o);
        const say = box.querySelector("#scFixSay"), btn = box.querySelector("#scFixGo");
        btn.disabled = true; say.textContent = "Working on it…";
        await new Promise(res => setTimeout(res, 30));
        let before, after, made;
        try {
          before = list.map(m => fixMetrics(a, m));
          made = list.map(m => smoothFix(a, m, o));
          made.forEach(m => FIXED.add(m));
          after = made.map(m => fixMetrics(a, m));
        } catch (e) { btn.disabled = false; say.textContent = "Couldn't fix the movement: a step went wrong. Try again."; console.warn("smooth and fix:", e); return; }
        if (!await change(["s" + i], () => { const rr = simRec(i); rr.motion = made[0]; if (made.length > 1) rr.more = made.slice(1); })) {
          btn.disabled = false; say.textContent = "Couldn't fix the movement: the scene is busy. Try again."; return;
        }
        MOTION_REPORTS.delete(r.guid || "");   // (the figures from copying it no longer apply)
        const sum = (xs, k) => xs.reduce((t, x) => t + x[k], 0), avg = (xs, k) => sum(xs, k) / xs.length;
        a.shown = null; posed(a); draw(); sideAndTop();
        closeDialog();
        toast(`Fixed: jitter ${avg(before, "jitter").toFixed(1)} to ${avg(after, "jitter").toFixed(1)} mm, planted feet sliding ${avg(before, "slide").toFixed(1)} to ${avg(after, "slide").toFixed(1)} cm/s, frames under the floor ${sum(before, "under")} to ${sum(after, "under")}, turns-around ${sum(before, "flips")} to ${sum(after, "flips")}.`, false, 0, {keep: true});
      };
    });
  }
  // (0.28) the face copied with a movement at this moment, or null
  function movedFace(a, at) {
    const list = copiedMoves(a.rec);
    let seg = list.length - 1;
    while (seg > 0 && at < list[seg].at) seg--;
    while (seg > 0 && !list[seg].face && at - list[seg].at < JOIN) seg--;   // (0.34: no face in the next one: the last face eases out with the join)
    const m = list[seg], F = m?.face;
    if (!F || at < m.at) return null;
    const n = m.lift.length, f = Math.min(n - 1, (at - m.at) * m.fps), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, k = F.names.length, out = {};
    F.names.forEach((nm, j) => { out[nm] = (F.v[f0 * k + j] + (F.v[f1 * k + j] - F.v[f0 * k + j]) * w) / 1000; });
    return out;
  }
  function mvStop() {
    MV.token = null;
    const bg = !!MV.job?.bg;   // (0.29: a search sent to the background carries on, with its video)
    if (MV.job && !bg) MV.job.off = true;
    if (MV.cutJob) MV.cutJob.off = true;
    MV.job = null; MV.cutJob = null;
    if (MV.url && !MV.used && !bg) URL.revokeObjectURL(MV.url);
    MV.url = ""; MV.used = false;
  }
  // (0.29) Scene closing: a search in the background stops, and found people not looked at are let go
  function mvStopAll() {
    if (MV.bgJob) { MV.bgJob.off = true; MV.bgJob = null; }
    if (MV.bgDone) { URL.revokeObjectURL(MV.bgDone.url); MV.bgDone = null; }
    MV.bgProg = "";
    mvStop();
  }
  // (0.61) Smooth and fix suggested when a copy's own figures are poor. Thresholds from the test clips: copies that
  // look right shook 6-34 mm with at most one frame under the floor and no turns-around; the poor ones (Vroom Vroom,
  // You da One, the Lindy and club clips) shook 54-186 mm, sank in 26-168 frames, or turned around.
  const FIX_ADVICE = new WeakMap(), FIXED = new WeakSet();
  function fixAdvice(a, r) {
    const list = copiedMoves(r);
    let bad = false;
    try {
      bad = list.some(m => {
        if (FIXED.has(m)) return false;   // (already through Smooth and fix: not suggested again)
        if (!FIX_ADVICE.has(m)) { const x = fixMetrics(a, m); FIX_ADVICE.set(m, x.jitter > 45 || x.flips > 0 || x.under > Math.max(5, 0.1 * m.lift.length)); }
        return FIX_ADVICE.get(m);
      });
    } catch (e) { console.warn("fix advice:", e); }
    return bad ? `<p class="hint" id="scMvAdvice">It shakes, turns around or sinks into the floor in places: Smooth and fix should help.</p>` : "";
  }
  function motionHtml(a, r, dis) {
    const m = r.motion, first = esc(a.sim?.first || r.name || "this Sim");
    return (m ? `<p class="sc-snd">${esc(m.name || "Copied from a video")}, ${((m.lift.length - 1) / m.fps).toFixed(1)} s</p>`
        + ((r.more || []).length ? `<p class="hint">Then ${r.more.length === 1 ? "1 more movement" : r.more.length + " more movements"}, each joined smoothly to the one before (${(copiedMoves(r).reduce((t, x) => Math.max(t, moveEnd(x)), 0) - m.at).toFixed(1)} s in all).</p>` : "")
        + field("Starts at (seconds)", `<input type="number" id="scMvAt" min="0" max="60" step="0.1" value="${m.at}"${dis ? " disabled" : ""}>`)
      : `<p class="hint">Copy how someone moves in a video onto ${first}.</p>`)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMvOpen"${dis ? " disabled" : ""}>${m ? "Another video…" : "Copy a dance or move from a video…"}</button>`
      + (m ? `<button type="button" class="btn small" id="scMvFix" title="Smooth it out, and keep feet on the floor"${dis ? " disabled" : ""}>Smooth and fix…</button><button type="button" class="btn small" id="scMvOff"${dis ? " disabled" : ""}>Remove</button>` : "") + `</div>`
      + (m && !S.anim ? `<p class="hint">It plays with the timeline: choose Timeline at the top.</p>` : "")
      + (m && !dis ? fixAdvice(a, r) : "")
      + (m && MOTION_REPORTS.get(r.guid) ? hintMore(esc(reportHead(MOTION_REPORTS.get(r.guid))), esc(reportLine(MOTION_REPORTS.get(r.guid), S.scene.free))) : "");
  }
  // (0.75) the music video maker, in musicvideo.js: loaded the first time it's opened
  // (1.07) after mp4write.js, its MP4 writer, shared with the video editor (videoedit.js, loaded the same way)
  const jsOnce = new Map();
  const jsLoad = src => jsOnce.get(src) || jsOnce.set(src, new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => { jsOnce.delete(src); no(new Error("its files didn't load")); }})))).get(src);
  const mvLoad = () => jsLoad("/studio/mp4write.js").then(() => jsLoad("/studio/musicvideo.js"));
  const veLoad = () => jsLoad("/studio/mp4write.js").then(() => Promise.all([jsLoad("/studio/videoedit.js"), jsLoad("/studio/videomake.js")]));
  // (1.05, plan A) the beat of a video copied in the Sims' style, as the music video maker finds a song's (its
  // beatsOf): poses then come to rest on the beat (gameStyle) in Scene's own copies too. Once a video; none when the
  // sound can't be read or has no clear beat.
  async function videoBeats(url) {
    if (!url) return null;
    if (MV.beatsFor?.url === url) return MV.beatsFor.got;
    let got = null;
    try { await mvLoad(); got = await window.StudioMusicVideo.beatsOf(url); } catch { got = null; }
    MV.beatsFor = {url, got};
    return got;
  }
  async function musicVideo(opts) {
    try {
      await mvLoad();
      window.StudioMusicVideo.open(opts);
    } catch (e) { toast(`Couldn't open the music video maker: ${lc(e.message || "it didn't load").replace(/\.$/, "")}. Try again.`, true); }
  }
  // (Part 7) Copy from a video: one box with two choices, a dance or a move (motionDialog) or a whole song as a
  // music video (musicvideo.js), and the music videos to carry on
  async function copyDialog() {
    const people = S.actors.map((a, k) => [k, a]).filter(([, a]) => a.sk && !isPet(a));
    if (!people.length) return toast("Add a Sim to the scene first, then copy a video onto them.", true);
    const si = selSims().filter(i => act(i)?.sk && !isPet(act(i))), first = si[0] ?? people[0][0];
    const onto = si.length ? andList(si.map(who)) : people.length === 1 ? who(people[0][0]) : "your Sims";
    let kept = [];
    try { kept = (await api("/api/studio/mv/list")).videos || []; } catch { kept = []; }
    if (!S.open) return;
    const found = MV.bgDone;
    dialog("Copy from a video", (found ? `<div class="sc-note"><p>The people in ${esc(found.name || "the video")} are found.</p><button type="button" class="btn small primary" id="scCpFound">See them</button></div>` : "")
      + `<div class="sc-cards">`
      + `<section class="sc-card" aria-labelledby="scCpH1"><h4 id="scCpH1">A dance or a move</h4><p class="hint">A few seconds of someone moving, copied onto ${esc(onto)}.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small primary" id="scCpMove">Choose a video or photo…</button></div>`
      + `<div class="sc-mvlink">${field("Or a link to a video file", `<input type="url" id="scCpUrl" maxlength="2000" placeholder="https://…/dance.mp4">`)}<button type="button" class="btn small" id="scCpGet">Get it</button></div></section>`
      + `<section class="sc-card" aria-labelledby="scCpH2"><h4 id="scCpH2">A whole song: a music video</h4><p class="hint">Each dancer in a song's video, copied onto a Sim, with the video's shots.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scCpSong">Choose the song's video…</button></div>`
      + `<input type="file" id="scCpSongIn" accept="video/mp4, video/webm, .mp4, .webm" hidden>`
      + `<p class="hint">It often takes most of an hour, and you can stop and carry on later.</p></section></div>`
      + (kept.length ? `<h4>Carry on</h4><ul class="sc-list">${kept.map(r => `<li class="sc-row"><div><b>${esc(r.name || "A music video")}</b><small>${r.file ? "Made" : r.parts ? `${r.parts} pieces of movement kept` : "Started"}</small></div>`
        + `<button type="button" class="btn small" data-sc-cp-open="${esc(r.id)}">${r.file ? "Open" : "Carry on"}</button><button type="button" class="btn small" data-sc-cp-del="${esc(r.id)}" title="Move it to the tracker's removed folder">Remove</button></li>`).join("")}</ul>` : "")
      + hintMore("The video never leaves this PC.", "Sites such as YouTube don't allow downloading their videos; if you have the video file, choose it. Only the last three music videos are kept."), box => {
      box.querySelector("#scCpFound")?.addEventListener("click", () => motionDialog(first));
      // (the dance or move: its own box, with the file chooser opened at once, or the link fetched)
      box.querySelector("#scCpMove").onclick = () => { motionDialog(first); $("#scMvFileIn")?.click(); };
      const getIt = () => {
        const url = box.querySelector("#scCpUrl").value.trim();
        if (!url) { box.querySelector("#scCpUrl").focus(); return toast("Paste a link to a video file first.", true); }
        motionDialog(first);
        const u = $("#scMvUrl"); if (u) { u.value = url; $("#scMvGet")?.click(); }
      };
      box.querySelector("#scCpGet").onclick = getIt;
      box.querySelector("#scCpUrl").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); getIt(); } };
      const fin = box.querySelector("#scCpSongIn");
      box.querySelector("#scCpSong").onclick = () => fin.click();
      fin.onchange = () => { const f = fin.files[0]; fin.value = ""; if (f) musicVideo({file: f}); };
      box.querySelectorAll("[data-sc-cp-open]").forEach(b => b.onclick = () => musicVideo({id: b.dataset.scCpOpen}));
      box.querySelectorAll("[data-sc-cp-del]").forEach(b => b.onclick = async () => {
        try { await api("/api/studio/mv/delete", {id: b.dataset.scCpDel}); toast("Removed"); copyDialog(); }
        catch (e) { toast(`Couldn't remove it: ${why(e)}. Try again.`, true); }
      });
    });
  }
  // the dialog: a video (a file, or a direct link fetched on the button), the part to use and its speed, then who is who
  // restore (0.29): a search finished in the background, shown again as it was left
  function motionDialog(i, restore = null) {
    mvStop();
    restore ||= MV.bgDone;   // (0.29: people found in the background are shown when it's opened again, however it's opened)
    if (restore && restore === MV.bgDone) { MV.bgDone = null; hint(); }
    const token = MV.token = {}, mine = () => MV.token === token;   // (a fetch or search from a dialog closed since is dropped)
    const people = () => S.actors.map((a, k) => [k, a]).filter(([, a]) => a.sk && !isPet(a));
    dialog("Copy a dance or move from a video",
      `<div class="sc-tools"><button type="button" class="btn small primary" id="scMvFile">Choose a video or photo…</button></div>`
      + `<input type="file" id="scMvFileIn" accept="video/mp4, video/webm, video/quicktime, .mp4, .webm, .mov, .m4v, image/jpeg, image/png, image/webp, .jpg, .jpeg, .png, .webp" hidden>`
      + `<div class="sc-mvlink">${field("Or a link to a video file", `<input type="url" id="scMvUrl" maxlength="2000" placeholder="https://…/dance.mp4">`)}<button type="button" class="btn small" id="scMvGet">Get it</button></div>`
      + hintMore("Choose a video or a photo, or drop one here.", "A photo gives each Sim the pose of the person you choose. Sites such as YouTube don't allow downloading their videos; if you have the video file, choose it. It's only looked at on this PC.")
      + `<div id="scMvBody"></div>`, box => {
      const body = box.querySelector("#scMvBody"), fin = box.querySelector("#scMvFileIn");
      let name = "", tracks = null, from = 0, step = 1 / MOTION_FPS, trim = null, cuts = [], cutsDone = false, frames = null, isPhoto = false;
      let srcFile = null, srcId = "", helperReady = false, cutSpans = [], cutsFound = false, pins = [], pickMode = null, helperPick = -1;   // (0.53: who the helper was asked to follow)   // (0.52: the player's clicks on people, and picking them)   // (0.51: cutsFound: the whole video's search ran)   // (0.32: parts already looked through for cuts, when the whole video wasn't)   // (0.32: the video for the capture helper: the file chosen, or the tracker's copy of a fetched one)
      api("/api/studio/helper").then(r => { helperReady = !!r.ready; const b = body.querySelector("#scMvHelp"); if (b && helperReady && !isPhoto) b.hidden = false; }).catch(() => {});
      const fmt = x => x.toFixed(1) + " s";
      const open = (url, nm, back = null) => {
        if (!mine()) { URL.revokeObjectURL(url); return; }
        if (MV.url && !MV.used) URL.revokeObjectURL(MV.url);
        MV.url = url; MV.used = false; name = nm; tracks = null; isPhoto = false; trim = null;
        if (MV.job && !MV.job.bg) { MV.job.off = true; MV.job = null; }   // (0.30: a search still running on the last one stops)
        if (MV.cutJob) MV.cutJob.off = true;   // (0.29: the last video's cuts, and its search for them, go with it)
        MV.cutJob = null; cuts = []; cutsDone = false; frames = null; cutSpans = []; cutsFound = false; pins = back?.pins ? back.pins.map(p => ({...p})) : []; pickMode = null;
        body.innerHTML = `<div class="sc-mvview"><video id="scMvVid" muted playsinline controls preload="auto"></video><canvas id="scMvDots" aria-hidden="true"></canvas></div><div id="scMvSet"><p class="hint">Opening the video…</p></div>`;
        const v = body.querySelector("#scMvVid");
        const cant = why2 => { body.querySelector("#scMvSet").innerHTML = `<p class="err">Couldn't open that video: ${why2}. Try it saved as an MP4 (H.264).</p>`; };
        v.onerror = () => cant(v.error?.code === 4 ? "its format can't be played here (often HEVC, from a phone)" : "it couldn't be read");
        v.onloadedmetadata = () => {
          if (!v.videoWidth) return cant("its picture couldn't be read, only its sound (often an HEVC video)");
          settings(v, back);
        };
        let prevT = 0;
        v.ontimeupdate = () => {   // (the preview loops between the trim points when playing crosses the end, not when it's moved past it)
          const cur = v.currentTime;
          if (!v.paused && trim && prevT <= trim.to && cur > trim.to && cur - prevT < 1) v.currentTime = trim.from;
          prevT = v.currentTime; dots(v); if (trim) trim.head();
        };
        v.onseeked = () => { dots(v); if (trim) trim.head(); };
        v.src = url;
      };
      // (0.30) a photo: the people in it found as in a two-frame video that stands still, and each chosen Sim takes
      // their pose (Use; one step of Undo)
      const openPhoto = async (file, nm) => {
        if (!mine()) return;
        if (MV.url && !MV.used) URL.revokeObjectURL(MV.url);
        if (MV.cutJob) MV.cutJob.off = true;
        if (MV.job && !MV.job.bg) { MV.job.off = true; MV.job = null; }
        box.onkeydown = null;   // (the last video's I, O and C keys)
        MV.url = ""; MV.used = false; MV.cutJob = null; name = nm; tracks = null; cuts = []; cutsDone = true; frames = null; isPhoto = true; trim = null; from = 0; step = 1 / MOTION_FPS;
        body.innerHTML = `<div class="sc-mvview"><canvas id="scMvImg" role="img" aria-label="The photo"></canvas><canvas id="scMvDots" aria-hidden="true"></canvas></div><div id="scMvSet"><p class="hint">Opening the photo…</p></div>`;
        const img = body.querySelector("#scMvImg");
        let bm;
        try { bm = await createImageBitmap(file); }   // (drawn straight from the file: the page's own pictures only come from the tracker)
        catch { if (mine()) body.querySelector("#scMvSet").innerHTML = `<p class="err">Couldn't open that photo: it couldn't be read. Try a JPEG or PNG.</p>`; return; }
        if (!mine() || !img.isConnected) return bm.close();
        const k = Math.min(1, 2048 / Math.max(bm.width, bm.height));   // (a very big photo drawn at most 2048 across)
        img.width = img.videoWidth = Math.round(bm.width * k); img.height = img.videoHeight = Math.round(bm.height * k);
        img.getContext("2d").drawImage(bm, 0, 0, img.width, img.height); bm.close();
        body.querySelector("#scMvSet").innerHTML = `<div class="sc-tools"><button type="button" class="btn small primary" id="scMvFind">Find the people</button></div><p class="hint" id="scMvProg" aria-live="polite">Up to 6 people.</p><div id="scMvWho"></div>`;
        body.querySelector("#scMvFind").onclick = () => find(img, 0.2);
        dots(img);
      };
      // the trim bar: two handles on one track over a strip of frames, a playhead; Set start / Set end from where the
      // video is; I and O keys; the arrows a tenth of a second (Shift: a second)
      const settings = (v, back = null) => {
        const dur = Math.max(0.2, isFinite(v.duration) ? v.duration : MOTION_MAX);   // (a recording whose length isn't written in it: up to 30 s)
        body.querySelector("#scMvSet").innerHTML = `<div class="sc-mvrow sc-pickbar" id="scMvPickBar" hidden></div>`   // (0.52: right under the video while picking)
          + `<div class="sc-trim" role="group" aria-label="The part of the video to use"><canvas id="scMvStrip" aria-hidden="true"></canvas><i id="scTrimSpan" aria-hidden="true"></i><i id="scTrimHead" aria-hidden="true"></i>`
          + `<input type="range" id="scTrimA" min="0" max="${dur}" step="0.05" value="0" aria-label="Start of the part to use">`
          + `<input type="range" id="scTrimB" min="0" max="${dur}" step="0.05" value="${Math.min(dur, 10)}" aria-label="End of the part to use"></div>`
          + `<div class="sc-mvrow sc-trimrow"><output id="scTrimSay" aria-live="polite"></output><button type="button" class="btn small" id="scTrimIn" title="Start the part here (I)">Set start here</button><button type="button" class="btn small" id="scTrimOut" title="End the part here (O)">Set end here</button></div>`
          + `<div class="sc-mvrow sc-trimrow"><output id="scMvCutSay" aria-live="polite">Looking for cuts…</output><button type="button" class="btn small" id="scCutAdd" title="Mark a cut where the video is (C)">Add a cut here</button></div><div class="sc-cutlist" id="scMvCutList"></div>`
          + `<div class="sc-mvrow">${field("Speed", `<select id="scMvSpeed">${SPEEDS.map(([k, t]) => `<option value="${k}"${k === (back?.speed ?? 1) ? " selected" : ""}>${t}</option>`).join("")}</select>`)}</div>`
          + `<div class="sc-tools"><button type="button" class="btn small primary" id="scMvFind">Find the people</button><button type="button" class="btn small" id="scMvPick" title="Click the person to follow in each shot">Pick who to follow…</button><button type="button" class="btn small" id="scMvBg" hidden>Keep going in the background</button>`
          + `<button type="button" class="btn small" id="scMvHelp"${helperReady ? "" : " hidden"} title="Fits a body with this PC's graphics card: one person, more accurate">Use the capture helper</button></div>`
          + `<label class="sc-check" id="scMvStillRow"${helperReady ? "" : " hidden"}><input type="checkbox" id="scMvStill" checked> The camera stays still (for the capture helper)</label>`
          + `<p class="hint" id="scMvProg" aria-live="polite">Up to 30 seconds of movement, and up to 6 people.</p><div id="scMvWho"></div>`;
        const A = body.querySelector("#scTrimA"), B = body.querySelector("#scTrimB"), say = body.querySelector("#scTrimSay");
        const show = () => {
          const pa = 100 * trim.from / dur, pb = 100 * trim.to / dur, sp = body.querySelector("#scTrimSpan");
          sp.style.left = pa + "%"; sp.style.width = (pb - pa) + "%";
          say.textContent = `From ${fmt(trim.from)} to ${fmt(trim.to)} (${fmt(trim.to - trim.from)})`;
          A.setAttribute("aria-valuetext", "Start " + fmt(trim.from)); B.setAttribute("aria-valuetext", "End " + fmt(trim.to));
          if (cutsDone || cuts.length) showCuts();   // (0.29: the part's own cuts listed)
        };
        trim = {from: back?.trim.from ?? 0, to: back?.trim.to ?? Math.min(dur, 10), dur, head: () => { const h = body.querySelector("#scTrimHead"); if (h) h.style.left = (100 * v.currentTime / dur) + "%"; }};
        A.value = trim.from; B.value = trim.to;
        const set = (which, t) => {
          t = Math.max(0, Math.min(dur, t));
          if (which === "from") trim.from = Math.min(t, trim.to - 0.2); else trim.to = Math.max(t, trim.from + 0.2);
          A.value = trim.from; B.value = trim.to; show();
        };
        A.oninput = () => { set("from", +A.value); v.currentTime = trim.from; A.style.zIndex = 2; B.style.zIndex = 1; };
        B.oninput = () => { set("to", +B.value); v.currentTime = trim.to; B.style.zIndex = 2; A.style.zIndex = 1; };
        if (trim.from > dur / 2) { A.style.zIndex = 2; B.style.zIndex = 1; }
        body.querySelector("#scTrimIn").onclick = () => set("from", v.currentTime);
        body.querySelector("#scTrimOut").onclick = () => set("to", v.currentTime);
        box.onkeydown = e => {   // (I and O, as video editors have them; not while typing in a box)
          if (/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) && e.target.type !== "range") return;
          if (e.ctrlKey || e.metaKey || e.altKey) return;   // (Ctrl+C copies)
          if (e.key === "i" || e.key === "I") { set("from", v.currentTime); e.preventDefault(); }
          if (e.key === "o" || e.key === "O") { set("to", v.currentTime); e.preventDefault(); }
          if (e.key === "c" || e.key === "C") { addCut(v.currentTime); e.preventDefault(); }
        };
        for (const R of [A, B]) R.addEventListener("keydown", e => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const d = (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 1 : 0.1);
          if (R === A) { set("from", trim.from + d); v.currentTime = trim.from; } else { set("to", trim.to + d); v.currentTime = trim.to; }
        });
        show(); trim.head(); strip(v, dur);
        body.querySelector("#scMvFind").onclick = () => { endPick(v); find(v, dur); };
        body.querySelector("#scMvPick").onclick = () => startPick(v, "shots");
        body.querySelector("#scMvHelp").onclick = () => { endPick(v); helperFind(v, dur); };
        if (helperReady) body.querySelector("#scMvStillRow").hidden = false;
        // (0.29) the cuts: looked for at once, in the background, from a copy of the video of their own; added and
        // taken away by hand too
        body.querySelector("#scCutAdd").onclick = () => addCut(v.currentTime);
        body.querySelector("#scMvCutList").onclick = e => {
          const go = e.target.closest("[data-cut-go]"), x = e.target.closest("[data-cut-x]");
          if (go) v.currentTime = cuts[+go.dataset.cutGo];
          if (x) { cuts.splice(+x.dataset.cutX, 1); cutsChanged(); }
        };
        if (back) { cuts = back.cuts.slice(); cutsDone = true; showCuts(); }
        else {
          const cj = MV.cutJob = {off: false, tick: (k, all) => { const o = body.querySelector("#scMvCutSay"); if (o && !cutsDone) o.textContent = `Looking for cuts: ${Math.round(100 * k / all)}%`; }};
          const ours = () => !cj.off && MV.cutJob === cj && mine();
          cj.done = findCuts(MV.url, 0, dur, cj, srcFile || (srcId ? `/api/studio/video?id=${srcId}` : null)).then(got => {
            if (!got || !ours()) return;
            cuts = [...new Set([...cuts, ...got])].sort((x, y) => x - y); cutsDone = true; cutsFound = true; cutsChanged();
          }).catch(() => { if (ours()) { cutsDone = true; showCuts("Couldn't look for cuts: the video didn't open a second time. Try again, or add them with Add a cut here."); } });
        }
        if (back?.frames) { from = back.from; step = back.step; showPeople(v, back.frames, back.n); }
      };
      const showCuts = msg => {
        const say = body.querySelector("#scMvCutSay"), list = body.querySelector("#scMvCutList"), bar = body.querySelector(".sc-trim");
        if (!say || !list || !bar) return;
        bar.querySelectorAll(".sc-cut").forEach(el => el.remove());
        for (const c of cuts) { const t = document.createElement("i"); t.className = "sc-cut"; t.style.left = (100 * c / trim.dur) + "%"; t.setAttribute("aria-hidden", "true"); bar.appendChild(t); }
        // (the part being used lists its own cuts; the whole video's are marked on the bar, which a music video can
        // have a hundred of)
        const inPart = cuts.map((c, k) => [c, k]).filter(([c]) => c > trim.from && c < trim.to), cutsWord = n2 => n2 === 1 ? "1 cut" : `${n2} cuts`;
        const partly = !cutsDone && cutSpans.length;   // (only parts looked through, not the whole video)
        say.textContent = msg || (!cutsDone && !partly && !cuts.length ? "Looking for cuts…" : !cuts.length ? (partly ? "No cuts found in this part." : "No cuts found.")
          : `${partly ? `${cutsWord(inPart.length)} in this part` : `${cutsWord(cuts.length)} in the video${cuts.length > inPart.length ? `, ${inPart.length} in this part` : ""}`}: each shot is followed on its own, and people are matched across cuts by their clothes.`);
        list.innerHTML = inPart.map(([c, k]) => `<span class="sc-chip"><button type="button" class="btn link small" data-cut-go="${k}" title="Go to this cut">${fmt(c)}</button><button type="button" class="btn link small" data-cut-x="${k}" title="Remove this cut" aria-label="Remove the cut at ${fmt(c)}">×</button></span>`).join("");
      };
      const addCut = t => {
        t = Math.round(t * 100) / 100;   // (where the video is, to a hundredth: the first frame of the new shot)
        if (cuts.some(c => Math.abs(c - t) < 0.15)) return;
        cuts.push(t); cuts.sort((x, y) => x - y); cutsChanged();
      };
      const cutsChanged = () => {
        showCuts();
        if (pickMode?.kind === "shots") { const v = body.querySelector("#scMvVid"); pickMode.stops = shotStops(); pickMode.at = Math.min(pickMode.at, pickMode.stops.length - 1); if (v) pickBar(v); }   // (0.52: the cuts came in while picking)
        if (tracks) { const prog = body.querySelector("#scMvProg"); if (prog) prog.textContent = "The cuts changed: find the people again to use them."; }
      };
      // (a strip of frames under the handles, from a second copy of the video so the one shown isn't moved)
      const strip = async (v, dur) => {
        const cv = body.querySelector("#scMvStrip");
        if (!cv) return;
        const n = 10, w = cv.width = 600, h = cv.height = 48, cw = w / n, src = document.createElement("video");
        src.muted = true; src.preload = "auto"; src.src = v.currentSrc || v.src;
        try { await new Promise((ok, no) => { src.onloadeddata = ok; src.onerror = no; setTimeout(no, 8000); }); } catch { src.removeAttribute("src"); src.load(); return; }
        if (!isFinite(dur)) return;
        const g = cv.getContext("2d");
        for (let k = 0; k < n && cv.isConnected; k++) {
          await seekTo(src, (k + 0.5) * dur / n);
          const sw = src.videoWidth, sh = src.videoHeight, sc = Math.max(cw / sw, h / sh);
          g.drawImage(src, (sw - cw / sc) / 2, (sh - h / sc) / 2, cw / sc, h / sc, k * cw, 0, cw, h);
        }
        src.removeAttribute("src"); src.load();
      };
      const find = async (v, dur) => {
        const f0 = isPhoto ? 0 : Math.max(0, Math.min(dur, trim?.from || 0)), speed = isPhoto ? 1 : +body.querySelector("#scMvSpeed").value || 1;
        let to = Math.max(f0, Math.min(dur, trim?.to ?? dur));
        if ((to - f0) / speed > MOTION_MAX) to = f0 + MOTION_MAX * speed;
        step = speed / MOTION_FPS; from = f0;
        const n = isPhoto ? 2 : Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor((to - f0) / step + 1e-6) + 1)), prog = body.querySelector("#scMvProg"), btn = body.querySelector("#scMvFind");
        if (MV.job) MV.job.off = true;
        // (0.29) the cuts found first, so the search uses them all; (0.32) a search of the whole video still going is
        // stopped and just this part looked through, which is quick
        if (!cutsDone && !cutSpans.some(([a, b]) => a <= f0 && b >= to)) {
          if (MV.cutJob) { MV.cutJob.off = true; MV.cutJob = null; }
          btn.disabled = true; prog.textContent = "Looking for cuts in this part…";
          const url0 = MV.url;
          const got = await findCuts(MV.url, f0, to, {off: false}, srcFile || (srcId ? `/api/studio/video?id=${srcId}` : null)).catch(() => null);
          if (!mine() || MV.url !== url0 || !v.isConnected) return;   // (0.74: another video was chosen meanwhile: this search is for the old one)
          btn.disabled = false;
          if (got) { cuts = [...new Set([...cuts, ...got])].sort((x, y) => x - y); cutSpans.push([f0, to]); showCuts(); }
          else showCuts("Couldn't look for cuts in this part: the video didn't open a second time. Try again, or add them with Add a cut here.");
        }
        // (0.29) the cuts inside the part, as frame numbers
        const usedCuts = cuts.slice(), cutFrames = usedCuts.filter(c => c > f0 && c < to).map(c => Math.ceil((c - f0) / step - 1e-6)).filter(k => k > 0 && k < n);
        const job = MV.job = {off: false, url: MV.url, tick: (k, all) => {
          job.going = true;   // (0.74: the model started; a failure after this is a frame that couldn't be read)
          const t = `Finding the people: ${Math.round(100 * k / all)}%`;
          if (prog.isConnected) prog.textContent = t;
          if (job.bg) { MV.bgProg = `${t} (in the background)`; hint(); }
        }};
        const bgBtn = body.querySelector("#scMvBg");
        btn.disabled = true; prog.textContent = "Getting the pose model ready (the first time takes a few seconds)…"; v.pause?.();
        endPick(v); const pickBtn = body.querySelector("#scMvPick"); if (pickBtn) pickBtn.disabled = true;   // (0.52: no picking while it looks)
        if (bgBtn && !MV.bgJob && !isPhoto) {   // (0.29: the dialog can be closed while it looks; a message says when the people are found. One at a time.)
          bgBtn.hidden = false;
          bgBtn.onclick = () => { job.bg = true; MV.bgJob = job; closeDialog(); toast("Still finding the people: a message will say when they're found."); };
        }
        let got;
        // (0.58: each click on the frame it was made on. 0.52 moved a click made in a shot's first 0.4 s onto the shot's
        // first frame, but that's often a dark or blurred frame with no one on it, and following already runs back from a
        // click to the shot's start: on Vroom Vroom, keeping the click where it was put the Sim 0.159 torso lengths from a
        // second body finder against 0.179 moved)
        const pinK = t => { const x = (t - f0) / step, k = Math.max(0, Math.min(n - 1, Math.round(x))); return cutFrames.includes(k) && x < k - 1e-6 ? k - 1 : k; };   // (a click before a cut stays in its own shot)
        const partPins = pins.filter(p => p.t >= f0 - 0.05 && p.t <= to + 0.05).map(p => ({who: p.who, k: pinK(p.t), x: p.x, y: p.y}));
        try { got = await bodyPoints(v, f0, n, step, job, cutFrames, cutsFound || cutSpans.some(([a, b]) => a <= f0 && b >= to), partPins); }
        catch (e) {
          console.warn("pose model:", e);
          if (job.bg) { MV.bgJob = null; MV.bgProg = ""; hint(); URL.revokeObjectURL(job.url); toast(`Couldn't find the people: ${job.going ? "a frame of the video couldn't be read" : "the pose model didn't start"}. Try again.`, true); return; }
          if (MV.job === job && mine()) { prog.textContent = ""; btn.disabled = false; if (bgBtn) bgBtn.hidden = true; toast(`Couldn't find the people: ${job.going ? "a frame of the video couldn't be read" : "the pose model didn't start"}. Try again.`, true); }
          return;
        }
        if (job.bg && !mine()) {   // (found in the background: kept until it's shown)
          if (MV.bgJob === job) MV.bgJob = null;
          MV.bgProg = ""; hint();
          if (!got || job.off || !S.open) { URL.revokeObjectURL(job.url); return; }
          if (MV.bgDone) URL.revokeObjectURL(MV.bgDone.url);
          const saved = MV.bgDone = {url: job.url, name, trim: {from: trim.from, to: trim.to}, cuts: usedCuts, speed, from: f0, step, n, frames: got, pins: pins.map(p => ({...p}))};
          hint();
          toast(`Found the people in ${name || "the video"}.`, false, 0, {keep: true, action: {label: "Show", run: () => { if (MV.bgDone !== saved || !S.open) return; motionDialog(i, saved); }}});
          return;
        }
        if (job.bg) { MV.bgJob = null; MV.bgProg = ""; hint(); }
        if (!got || MV.job !== job || !mine()) return;
        MV.job = null; btn.disabled = false; if (bgBtn) bgBtn.hidden = true;
        { const pickBtn = body.querySelector("#scMvPick"); if (pickBtn) pickBtn.disabled = false; }
        showPeople(v, got, n);
      };
      // (0.32) the capture helper: GVHMR on this PC's graphics card fits a body to the part being used (one person, the
      // one it finds most), more accurate than the page's own look, above all in depth. Its answer becomes the person.
      const helperFind = async (v, dur) => {
        const prog = body.querySelector("#scMvProg"), btn = body.querySelector("#scMvHelp"), fb = body.querySelector("#scMvFind");
        const f0 = Math.max(0, Math.min(dur, trim?.from || 0)), speed = +body.querySelector("#scMvSpeed").value || 1;
        let to = Math.max(f0, Math.min(dur, trim?.to ?? dur));
        if ((to - f0) / speed > MOTION_MAX) to = f0 + MOTION_MAX * speed;
        const still = !!body.querySelector("#scMvStill")?.checked, job = MV.job = {off: false};
        btn.disabled = fb.disabled = true; v.pause();
        const done = msg => { if (mine()) { btn.disabled = fb.disabled = false; if (msg) prog.textContent = msg; } if (MV.job === job) MV.job = null; };
        try {
          if (!srcId) {   // (the file chosen, to the tracker in pieces of about 3 MB)
            if (!srcFile) return done("Couldn't use the capture helper: it needs the video file. Choose it again.");
            const id = await sendVideo(srcFile, pct => { prog.textContent = `Giving the video to the capture helper: ${pct}%`; }, () => job.off || !mine());
            if (!id) return done();
            srcId = id;
          }
          let st;
          // (0.53) who to follow: the clicks for the first person picked in this part, and the part's cuts
          const inPins = pins.filter(p => p.t >= f0 - 0.05 && p.t <= to + 0.05), lead = inPins.length ? Math.min(...inPins.map(p => p.who)) : -1;
          const hp = inPins.filter(p => p.who === lead).map(p => ({t: Math.max(0, Math.min(to - f0, Math.round((p.t - f0) * 1000) / 1000)), x: p.x, y: p.y}));
          const hc = cuts.filter(c => c > f0 && c < to).map(c => Math.round((c - f0) * 1000) / 1000);
          try { st = await api("/api/studio/helper/start", {id: srcId, from: Math.round(f0 * 1000) / 1000, length: Math.round((to - f0) * 1000) / 1000, still, ...(hp.length ? {picks: hp, cuts: hc} : {})}); helperPick = lead; }
          catch (e) { if (srcFile && /isn't there any more/.test(e.message || "")) srcId = ""; throw e; }   // (the tracker no longer keeps it: sent again next time)
          let res = null;
          const stop = () => api("/api/studio/helper/cancel", {job: st.job}).catch(() => {});
          while (true) {
            if (job.off || !mine()) { stop(); return done(); }   // (the dialog closed, or another search began: the helper stops too)
            await new Promise(r => setTimeout(r, 1000));
            const s2 = await api(`/api/studio/helper/status?job=${encodeURIComponent(st.job)}`);
            if (s2.state === "error") return done(`Couldn't use the capture helper: ${lc(s2.error || "it stopped").replace(/\.$/, "")}. Try again, or use Find the people.`);
            prog.textContent = `The capture helper: ${s2.progress}%, ${s2.what}.`;
            if (s2.state === "done") { res = s2.result; break; }
          }
          if (!res || job.off || !mine()) return done();
          // (its frames, one per frame of the video, read at Studio's own rate and speed)
          step = speed / MOTION_FPS; from = f0;
          const n = Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor((to - f0) / step + 1e-6) + 1));
          const pick = k => res.frames[Math.min(res.frames.length - 1, Math.round(k * step * res.fps))];
          const f = Array.from({length: n}, (_, k) => { const r2 = pick(k); return {w: r2.w, img: r2.img || null, id: 0}; });
          const inPart = new Set(cuts.filter(c => c > f0 && c < f0 + (n - 1) * step).map(c => Math.ceil((c - f0) / step - 1e-6)).filter(k => k > 0 && k < n));   // (0.51: the cuts in its part, as frames)
          const tr = {f, seen: 1, aspect: v.videoWidth / v.videoHeight, cuts: inPart, stillCamera: still, metric: true, helper: true, ...(helperPick >= 0 ? {pick: helperPick} : {}),
                      root: Array.from({length: n}, (_, k) => pick(k).root)};
          done("");
          showPeople(v, null, n, [tr]);
        } catch (e) {
          done(`Couldn't use the capture helper: ${lc(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again, or use Find the people.`);
        }
      };
      // who was found, and the choices for using them (after a search, or a search finished in the background)
      // (0.52) where a picked person went missing for more than 0.4 s inside a shot, or jumped further than a person
      // moves: the moments to check (seconds into the video), twelve at most
      const unsureMoments = () => {
        const out = [], N = tracks?.[0]?.f.length || 0, gapMin = Math.round(0.4 * MOTION_FPS), cut = [...(frames?.cuts || [])];   // (0.4 s of the movement: frames are MOTION_FPS a second of it)
        for (const m of frames?.missed || []) out.push({t: from + m.k * step, who: m.who});   // (clicked, but no one found there)
        const torso = p => Math.max(0.02, Math.hypot((p.img[11][0] + p.img[12][0]) / 2 - hipOf(p)[0], (p.img[11][1] + p.img[12][1]) / 2 - hipOf(p)[1]));
        const bounds = [0, ...cut.filter(c => c > 0 && c < N).sort((x, y) => x - y), N];
        for (const tr of tracks || []) {
          if (tr.pick === undefined) continue;
          for (let s = 0; s + 1 < bounds.length; s++) {   // (shot by shot)
            const a = bounds[s], b = bounds[s + 1];
            let last = -1, any = false;
            for (let f = a; f < b; f++) {
              const p = tr.f[f];
              if (!p) continue;
              if (!any && f - a > gapMin) out.push({t: from + Math.round((a + f) / 2) * step, who: tr.pick});   // (found late in the shot)
              any = true;
              if (last >= 0 && f - last > gapMin) out.push({t: from + Math.round((last + f) / 2) * step, who: tr.pick});   // (missing in between)
              else if (last >= 0 && f - last <= 2 && Math.hypot(hipOf(p)[0] - hipOf(tr.f[last])[0], hipOf(p)[1] - hipOf(tr.f[last])[1]) > 1.2 * Math.max(torso(p), torso(tr.f[last]))) out.push({t: from + f * step, who: tr.pick});   // (a jump: someone else?)
              last = f;
            }
            if (any && b - last > gapMin) out.push({t: from + Math.round((last + b) / 2) * step, who: tr.pick});   // (lost before the shot ends)
            else if (!any && b - a > gapMin) out.push({t: from + Math.round((a + b) / 2) * step, who: tr.pick});   // (not found in the shot at all)
          }
        }
        const blank = t => { const f = Math.round((t - from) / step); return Array.isArray(frames?.[f]) && !frames[f].length; };   // (no one at all there: a black frame, nothing to click)
        const seen = new Set();
        return out.map(m => ({t: Math.round(m.t * 100) / 100, who: m.who})).sort((a, b) => a.t - b.t)
          .filter(m => { const key = m.t + "|" + m.who; if (seen.has(key)) return false; seen.add(key); return !pins.some(p => p.who === m.who && Math.abs(p.t - m.t) < 0.3) && !blank(m.t); }).slice(0, 12);
      };
      const showPeople = (v, got, n, given = null) => {
        const prog = body.querySelector("#scMvProg"), f0 = from;
        if (given) {   // (0.32: the capture helper's one person; no frames of the page's own)
          frames = Object.assign([], {cuts: given[0]?.cuts || new Set(), cutsKnown: cutsFound || cutSpans.some(([a, b]) => a <= from && b >= from + (n - 1) * step), vw: v.videoWidth, vh: v.videoHeight});
          MV.frames = null; tracks = given;
        } else {
          frames = got;
          MV.frames = frames;   // (kept for the page checks and for looking into a video that went wrong)
          tracks = follow(frames);
          tracks.forEach(t => { t.aspect = frames.vw / frames.vh; t.cuts = frames.cuts; t.stillCamera = stillCamera(frames, t); });   // (0.29: for anchoring the points to the picture, and each shot on its own; 0.31: whether the camera stood still)
        }
        if (!tracks.length) { prog.textContent = isPhoto ? "No one was found in the photo. Try one where a whole person is in view." : "No one was found in that part of the video. Try a part where a whole person is in view."; body.querySelector("#scMvWho").innerHTML = ""; return; }
        prog.textContent = tracks.length > 1 ? `${tracks.length} people found: click one on the ${isPhoto ? "photo" : "video"} to give them to ${act(i)?.sim?.first || "this Sim"}, or choose below.` : "One person found.";
        const lead = tracks[0], orbitGuess = given ? false : (() => { try { return orbitLikely(frames, lead.f, motionFrom(act(i) || people()[0]?.[1], cleanTrack(lead), true, false, true)); } catch { return false; } })();
        const who = people(), sel = (k, dflt) => `<select data-mv-who="${k}"><option value="">Not used</option>${who.map(([j, a]) => `<option value="${j}"${j === dflt ? " selected" : ""}>${esc(a.rec.name || "A Sim")}</option>`).join("")}</select>`;
        const unsure = given ? [] : unsureMoments(), leadK = Math.max(0, tracks.findIndex(t => t.pick !== undefined));   // (0.52: the first person picked gets this Sim)
        body.querySelector("#scMvWho").innerHTML = (unsure.length ? `<div class="sc-mvrow"><p class="hint">Not sure of ${unsure.length === 1 ? "one moment" : unsure.length + " moments"} for the people you picked.</p><button type="button" class="btn small" id="scMvUnsure">Check them</button></div>` : "")
          + tracks.map((tr, k) => field(`Person ${k + 1}${tr.pick !== undefined ? " (picked)" : ""} (in ${Math.round(tr.seen * 100)}% of it)`, sel(k, k === leadK ? i : k === 0 && leadK !== 0 ? (who[leadK]?.[0] ?? -1) : (who[k]?.[0] ?? -1)))).join("")
          + `<label class="sc-check"><input type="checkbox" id="scMvFeet" checked> Keep feet on the floor</label>`
          + `<label class="sc-check"><input type="checkbox" id="scMvHands"${store.get("scMvHands", true) ? " checked" : ""}> Hands and fingers too</label>`
          + `<label class="sc-check"><input type="checkbox" id="scMvFace"${store.get("scMvFace", false) ? " checked" : ""}> Their face too</label>`
          + (frames?.light?.some(Boolean) ? `<label class="sc-check"><input type="checkbox" id="scMvLight"${store.get("scMvLight", false) ? " checked" : ""}> Copy the lighting too</label>` : "")
          + (isPhoto ? "" : `<label class="sc-check"><input type="checkbox" id="scMvGame"${store.get("scMvGame", false) ? " checked" : ""}> Move like a Sims 2 animation</label>`
          + hintMore("Pose to pose, as the game's own animations move.", "The upper body eases from one pose to the next where the person pauses, a little bigger, and the hands take the game's own shapes. The legs stay as copied, so the feet don't slide.")
          + (given ? `<p class="hint">Fitted by the capture helper.</p>` : `<label class="sc-check"><input type="checkbox" id="scMvCam"> Copy the camera's moves too (zoom, framing)</label>`)
          + (given ? "" : field("When they turn", `<select id="scMvOrbit"><option value="">They turn</option><option value="1"${orbitGuess ? " selected" : ""}>The camera goes round them</option></select>`))
          + (orbitGuess ? `<p class="hint">The background slides as they turn, so the camera probably went round them.</p>` : "")
          + field("Starts at (seconds on the timeline)", `<input type="number" id="scMvStart" min="0" max="59" step="0.1" value="${(Math.round(S.time * 10) / 10).toFixed(1)}">`)
          + (people().some(([, a]) => a.rec.motion) ? field("With movement they already have", `<select id="scMvAfter"><option value="1">Put this after it, joined smoothly</option><option value="">Replace it</option></select>`) : ""))
          // (0.29) the backup when the numbers still jump from one person to another: swapped from where it happens
          + (tracks.length > 1 && !isPhoto ? `<div class="sc-mvrow sc-swaprow">${field("Swap", `<select id="scSwA">${tracks.map((_, k) => `<option value="${k}">Person ${k + 1}</option>`).join("")}</select>`)}${field("with", `<select id="scSwB">${tracks.map((_, k) => `<option value="${k}"${k === 1 ? " selected" : ""}>Person ${k + 1}</option>`).join("")}</select>`)}<button type="button" class="btn small" id="scSwap">Swap from here</button></div>`
            + hintMore("If a number jumps from one person to another, stop the video where it happens and swap them.", "The swap runs from that moment to the next cut, or to the end. Swap the same two again to put it back.") : "")
          + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scMvUse">${isPhoto ? "Use the pose" : "Use"}</button></div>`;
        body.querySelector("#scMvUse").onclick = () => use(n);
        const un = body.querySelector("#scMvUnsure");
        if (un) un.onclick = () => { startPick(v, "unsure", unsure.map(m => m.t), unsure.map(m => m.who)); toast("Click them at each moment, then Find the people again."); };
        const sw = body.querySelector("#scSwap");
        if (sw) sw.onclick = () => {
          const a = +body.querySelector("#scSwA").value, b = +body.querySelector("#scSwB").value, N = tracks[0].f.length, f = Math.round((v.currentTime - from) / step);
          if (a === b) return toast("Choose two different people to swap.", true);
          if (f < 0 || f >= N) return toast("Go to the moment in the chosen part where they swap, then try again.", true);
          const end = [...(frames.cuts || [])].filter(c => c > f).sort((x, y) => x - y)[0] ?? N;
          const T = tracks;
          swapPeople(a, b, f, end, v);
          toast(`Swapped ${a + 1} and ${b + 1} from ${fmt(v.currentTime)}.`, false, 0, {action: {label: "Undo", run: () => { if (mine() && tracks === T) swapPeople(a, b, f, end, v); }}});
        };
        if (!isPhoto) v.currentTime = f0;
        dots(v);
      };
      // (0.30) a photo's people as poses: each chosen Sim takes the pose of the first frame (and the face, as its
      // sliders, if that was ticked), in one step of Undo
      // (0.31) several people copied together: each Sim placed as their person stands, across the picture and how far
      // from the camera (the path from the picture, cleanTrack's root, at the start), round where the Sims are now,
      // seen from where the scene's camera looks (0.55: with a camera that moved too, as they stand in its first frame). [[j, {x, y}], ...]
      const layoutFrom = picks => {
        if (picks.length < 2) return [];
        picks = picks.filter(([, j]) => !simRec(j)?.locked && !simRec(j)?.seat);   // (locked or seated Sims stay where they are)
        if (picks.length < 2) return [];
        const at0 = picks.map(([k, j]) => [j, cleanTrack(tracks[k]).root?.[0]]);
        if (at0.some(([, r]) => !r)) return [];
        const yaw = cam().yaw || 0, right = [-Math.cos(yaw), Math.sin(yaw)], away = [-Math.sin(yaw), -Math.cos(yaw)];
        const mean = c => at0.reduce((t, [, r]) => t + r[c], 0) / at0.length, mL = mean(0), mD = mean(1);
        const places = at0.map(([j]) => simRec(j).place), cx = places.reduce((t, pl) => t + (pl.x || 0), 0) / places.length, cy = places.reduce((t, pl) => t + (pl.y || 0), 0) / places.length;
        return at0.map(([j, r]) => { const l = r[0] - mL, d = r[1] - mD; return [j, {x: Math.round((cx + l * right[0] + d * away[0]) * 1000) / 1000, y: Math.round((cy + l * right[1] + d * away[1]) * 1000) / 1000}]; });
      };
      const usePose = async (made, picks, lightT = null) => {
        if (S.playing) return toast("Stop the timeline first, then use the pose.", true);
        made = made.filter(([j]) => { const a = act(j); return a?.sk && !a.rec.locked && !a.busy; });
        if (!made.length) return toast("Couldn't use the pose: those Sims are locked or still loading. Try again.", true);
        const keys = made.map(([j]) => "s" + j), where = layoutFrom(picks.filter(([, j]) => made.some(([m]) => m === j)));
        for (const [j] of made) { const a = act(j); if (a) a.pins = null; }
        await change(lightT ? [...keys, "bg"] : keys, () => {
          for (const [j, pl] of where) Object.assign(simRec(j).place, pl);   // (0.31: placed as they stand in the photo)
          if (lightT) { S.scene.lighttrack = {at: 0, fps: MOTION_FPS, v: lightT[0]}; S.scene.light = "copied"; }   // (0.32: lit as the photo is)
          for (const [j, mo] of made) {
            const a = act(j);
            if (!a?.sk) continue;
            const sk2 = moved({rec: {motion: {...mo, at: 0}}}, M.copySk(a.start0 || a.sk), 0);
            a.sk.q = sk2.q.map(q => q.slice()); a.sk.t = sk2.t.map(t => t.slice());
            const fw = movedFace({rec: {motion: {...mo, at: 0}}}, 0);
            if (fw) { delete fw.look_x; delete fw.look_y; a.rec.face = {...(a.rec.face || {}), ...Object.fromEntries(Object.entries(fw).filter(([, v]) => Math.abs(v) > 0.02).map(([k, v]) => [k, Math.round(v * 100) / 100]))}; }
            a.rec.look = "";
            limit(a);
          }
        });
        closeDialog();
        for (const [j] of made) { const a = act(j); if (a) { posed(a); express(a); } }
        draw(); sideAndTop();
        toast(made.length > 1 ? "Poses copied from the photo." : "Pose copied from the photo.");
      };
      const swapPeople = (a, b, f, end, v) => {
        for (let g = f; g < end; g++) [tracks[a].f[g], tracks[b].f[g]] = [tracks[b].f[g], tracks[a].f[g]];
        for (const t of tracks) t.seen = t.f.filter(Boolean).length / Math.max(1, t.f.length);
        body.querySelectorAll("[data-mv-who]").forEach(s2 => { const k = +s2.dataset.mvWho, sp = s2.closest("label")?.querySelector("span"); if (sp) sp.textContent = `Person ${k + 1} (in ${Math.round(tracks[k].seen * 100)}% of it)`; });
        dots(v);
      };
      // (0.52) picking who to follow: the part's shots one by one (or the moments it wasn't sure of), the video
      // stopped at each; a click on a person pins them as the person number chosen, from that moment
      const shotStops = () => {
        const a = trim?.from ?? 0, b = trim?.to ?? 0, starts = [a, ...cuts.filter(c => c > a + 0.05 && c < b - 0.1)];
        return starts.map((s, j) => Math.min(s + 0.12, (starts[j + 1] ?? b) - 0.02));
      };
      const pickBar = v => {
        const bar = body.querySelector("#scMvPickBar");
        if (!bar) return;
        bar.hidden = !pickMode;
        if (!pickMode) return;
        const P = pickMode, here = pins.filter(p => Math.abs(p.t - v.currentTime) < 0.15).map(p => p.who);
        const key = [P.kind, P.at, P.stops.length, P.who, pins.length, here.join()].join("|");
        if (bar.dataset.key === key) return;   // (only when something changed: a button keeps its focus while the video plays)
        bar.dataset.key = key;
        bar.innerHTML = `<p class="hint">${P.kind === "shots" ? `Shot ${P.at + 1} of ${P.stops.length}` : `Moment ${P.at + 1} of ${P.stops.length} it wasn't sure of Person ${P.who + 1}`}: click Person ${P.who + 1} on the video${here.includes(P.who) ? " (picked here)" : ""}. You can also stop the video anywhere and click.</p>`
          + `<div class="sc-seg" role="group" aria-label="Which person">${PERSON_COLOURS.map((c, k) => `<button type="button" class="chip-btn${k === P.who ? " on" : ""}" data-pick-who="${k}" aria-pressed="${k === P.who}" style="border-color:${c}">Person ${k + 1}</button>`).join("")}</div>`
          + `<div class="sc-tools"><button type="button" class="btn small" data-pick-go="-1"${P.at ? "" : " disabled"}>Previous</button><button type="button" class="btn small" data-pick-go="1"${P.at < P.stops.length - 1 ? "" : " disabled"}>Next</button>`
          + `<button type="button" class="btn small" id="scPickClear"${here.length ? "" : " disabled"}>Clear here</button><button type="button" class="btn small primary" id="scPickDone">Done (${pins.length} picked)</button></div>`;
      };
      const goStop = (v, j) => {
        if (!pickMode) return;
        pickMode.at = Math.max(0, Math.min(pickMode.stops.length - 1, j));
        if (pickMode.whos) pickMode.who = pickMode.whos[pickMode.at];   // (a moment it wasn't sure of: who it's about)
        v.pause(); v.currentTime = pickMode.stops[pickMode.at]; pickBar(v);
      };
      const startPick = (v, kind, stops = null, whos = null) => {
        if (isPhoto || !v.duration) return;
        if (MV.job && !MV.job.bg) return toast("Wait for Find the people to finish, then pick.", true);   // (the search moves the same video)
        stops = stops || shotStops();
        if (!stops.length) return;
        pickMode = {kind, stops, whos, at: 0, who: pickMode?.who ?? 0};
        goStop(v, 0); dots(v);
      };
      const endPick = v => { if (!pickMode) return; pickMode = null; pickBar(v); dots(v); };
      body.addEventListener("click", e => {
        const v = body.querySelector("#scMvVid");
        if (!pickMode || !v) return;
        const w = e.target.closest("[data-pick-who]"), go = e.target.closest("[data-pick-go]");
        if (w) { pickMode.who = +w.dataset.pickWho; pickBar(v); return; }
        if (go) { goStop(v, pickMode.at + +go.dataset.pickGo); return; }
        if (e.target.closest("#scPickClear")) { pins = pins.filter(p => Math.abs(p.t - v.currentTime) >= 0.15); pickBar(v); dots(v); return; }
        if (e.target.closest("#scPickDone")) { endPick(v); return; }
        if (e.target !== v || !v.videoWidth) return;
        const r = v.getBoundingClientRect(), sc = Math.min(r.width / v.videoWidth, r.height / v.videoHeight);
        const x = (e.clientX - r.left - (r.width - v.videoWidth * sc) / 2) / (v.videoWidth * sc), y = (e.clientY - r.top - (r.height - v.videoHeight * sc) / 2) / (v.videoHeight * sc);
        if (x < 0 || x > 1 || y < 0 || y > 0.88) return;   // (the video's own controls)
        e.preventDefault(); e.stopImmediatePropagation(); v.pause();
        const t = Math.round(v.currentTime * 1000) / 1000;
        pins = pins.filter(p => !(p.who === pickMode.who && Math.abs(p.t - t) < 0.15));
        pins.push({who: pickMode.who, t, x: Math.round(x * 1000) / 1000, y: Math.round(y * 1000) / 1000});
        pins.sort((a, b) => a.t - b.t);
        pickBar(v); dots(v);
        if (pickMode.kind === "shots" && pickMode.at < pickMode.stops.length - 1) setTimeout(() => goStop(v, pickMode ? pickMode.at + 1 : 0), 250);   // (on to the next shot)
      }, true);
      const dots = v => {   // (who is who: each person's lines and number on the video)
        const cv = body.querySelector("#scMvDots");
        if (!cv || !v.videoWidth) return;
        cv.width = v.clientWidth; cv.height = v.clientHeight;
        const g = cv.getContext("2d"); g.clearRect(0, 0, cv.width, cv.height);
        const sc = Math.min(cv.width / v.videoWidth, cv.height / v.videoHeight), ox = (cv.width - v.videoWidth * sc) / 2, oy = (cv.height - v.videoHeight * sc) / 2;
        for (const p of isPhoto ? [] : pins) {   // (0.52: the clicks near this moment: a ring and the number)
          if (Math.abs(p.t - v.currentTime) > 0.15) continue;
          const px = ox + p.x * v.videoWidth * sc, py = oy + p.y * v.videoHeight * sc;
          g.strokeStyle = PERSON_COLOURS[p.who % PERSON_COLOURS.length]; g.lineWidth = 3;
          g.beginPath(); g.arc(px, py, 14, 0, 2 * Math.PI); g.stroke();
          g.font = "bold 14px system-ui, sans-serif"; g.fillStyle = g.strokeStyle; g.fillText(String(p.who + 1), px - 4, py + 5);
        }
        if (pickMode) pickBar(v);
        if (!tracks || pickMode) return;
        const f = isPhoto ? 0 : Math.round((v.currentTime - from) / step), xy = p => [ox + p[0] * v.videoWidth * sc, oy + p[1] * v.videoHeight * sc];
        const LINES = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28]];
        tracks.forEach((tr, k) => {
          const p = tr.f[f];
          if (!p) return;
          g.strokeStyle = PERSON_COLOURS[k % PERSON_COLOURS.length]; g.lineWidth = 3;
          for (const [x, y] of LINES) { const [ax, ay] = xy(p.img[x]), [bx, by] = xy(p.img[y]); g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke(); }
          const [nx, ny] = xy(p.img[0]);
          g.font = "bold 16px system-ui, sans-serif"; g.fillStyle = "#000"; g.fillRect(nx - 10, ny - 34, 20, 22); g.fillStyle = g.strokeStyle; g.fillText(String(k + 1), nx - 5, ny - 17);
        });
      };
      // (click a person on the video: they're given to the Sim this was opened for; whoever had that Sim gives it up)
      body.addEventListener("click", e => {
        const cv = body.querySelector("#scMvDots"), v = body.querySelector("#scMvVid, #scMvImg");
        if (!tracks || !cv || !v || e.target !== v || !v.videoWidth || pickMode) return;
        const r = v.getBoundingClientRect(), sc = Math.min(r.width / v.videoWidth, r.height / v.videoHeight);
        const x = (e.clientX - r.left - (r.width - v.videoWidth * sc) / 2) / (v.videoWidth * sc), y = (e.clientY - r.top - (r.height - v.videoHeight * sc) / 2) / (v.videoHeight * sc);
        if (y > 0.88 && !isPhoto) return;   // (the video's own controls)
        const f = isPhoto ? 0 : Math.round((v.currentTime - from) / step);
        let best = -1, bd = 0.25;
        tracks.forEach((tr, k) => {
          const p = tr.f[f];
          if (!p) return;
          const b = boxOf(p.img), inside = x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3], d = inside ? 0 : Math.hypot(x - (b[0] + b[2]) / 2, y - (b[1] + b[3]) / 2);
          if (d < bd) { bd = d; best = k; }
        });
        if (best < 0) return;
        e.preventDefault();
        body.querySelectorAll("[data-mv-who]").forEach(sel => { if (+sel.dataset.mvWho === best) sel.value = String(i); else if (sel.value === String(i)) sel.value = ""; });
        toast(`Person ${best + 1} chosen for ${act(i)?.sim?.first || "this Sim"}`);
      });
      const use = async n => {
        if (MV.job && !MV.job.bg && !MV.job.off) return toast("Wait for Find the people to finish, then try again.", true);   // (0.74: they read the same video)
        const picks = [...body.querySelectorAll("[data-mv-who]")].map(s => [+s.dataset.mvWho, s.value === "" ? -1 : +s.value]).filter(([, j]) => j >= 0 && act(j)?.sk);
        if (!picks.length) return toast("Choose which Sim copies each person.", true);
        if (new Set(picks.map(p => p[1])).size !== picks.length) return toast("Each Sim can copy one person.", true);
        const dur = (n - 1) / MOTION_FPS, feet = !!body.querySelector("#scMvFeet")?.checked;
        const at0 = Math.max(0, Math.min(60 - dur, Math.round((+body.querySelector("#scMvStart")?.value || 0) * 10) / 10));
        // (0.28) the closer pass for hands and the face, person by person, with its progress shown
        const wantHands = !!body.querySelector("#scMvHands")?.checked, wantFace = !!body.querySelector("#scMvFace")?.checked;
        const game = !!body.querySelector("#scMvGame")?.checked, copyLight = !!body.querySelector("#scMvLight")?.checked;
        if (body.querySelector("#scMvLight")) store.set("scMvLight", copyLight);
        const lightT = copyLight ? lightTrack(frames.light, n, frames.cuts) : null;   // (0.32)
        store.set("scMvHands", wantHands); store.set("scMvFace", wantFace); if (body.querySelector("#scMvGame")) store.set("scMvGame", game);
        const details = new Map();
        // (0.58) a second, harder look at each chosen person's frames that can't be right, on a copy of their track (so
        // using it again starts from what was found), before hands, the face and their movement
        const use = new Map(picks.map(([k]) => [k, {...tracks[k], f: tracks[k].f.slice()}]));
        if (!isPhoto && (CAPTURE.second || CAPTURE.facing) && picks.some(([k]) => !tracks[k].helper)) {
          const ub = body.querySelector("#scMvUse"), prog = body.querySelector("#scMvProg"), vid = body.querySelector("#scMvVid");
          if (ub) ub.disabled = true;
          if (vid) { vid.pause(); vid.controls = false; }
          const job = MV.job = {off: false};
          try {
            for (const [k] of picks) {
              if (tracks[k].helper) continue;
              const got = !CAPTURE.second ? null : await secondLook(vid, use.get(k), from, step, job, (q, all) => { if (prog) prog.textContent = `Looking again at moments that can't be right: ${Math.round(100 * q / all)}%`; });
              use.get(k).second = got;
              if (CAPTURE.facing) { if (prog) prog.textContent = "Checking which way they face…"; use.get(k).facing = await facingCheck(vid, use.get(k), from, step, job); }
              if (job.off || !mine()) return;
            }
          } catch (e) { console.warn("second look:", e); }   // (it only improves what's there: without it, the movement is made as before)
          finally { if (ub) ub.disabled = false; if (vid) vid.controls = true; if (prog) prog.textContent = ""; if (MV.job === job) MV.job = null; }
          if (job.off || !mine()) return;
        }
        if (wantHands || wantFace) {
          const ub = body.querySelector("#scMvUse"), prog = body.querySelector("#scMvProg"), vid = body.querySelector("#scMvVid, #scMvImg");
          if (ub) ub.disabled = true;
          // (the pass seeks the preview video itself: held still, without its controls, so the frames it crops are its own)
          if (vid && !isPhoto) { vid.pause(); vid.controls = false; }
          const job = MV.job = {off: false, tick: (k, all) => { if (prog) prog.textContent = `Looking closely at hands${wantFace ? " and faces" : ""}: ${Math.round(100 * k / all)}%`; }};
          try {
            for (const [k] of picks) { const d = await detailPass(vid, use.get(k), from, step, {hands: wantHands, face: wantFace}, job); if (!d) return; details.set(k, d); }
          } catch (e) {
            if (mine()) toast(`Couldn't look closely at the hands and face: ${(e.message || "the model didn't start").replace(/\.$/, "")}. Try again.`, true);
            return;   // (the dialog stays open, so it can be tried again or the boxes unticked)
          } finally { if (ub) ub.disabled = false; if (vid && !isPhoto) vid.controls = true; if (prog) prog.textContent = ""; if (MV.job === job) MV.job = null; }
          if (job.off || !mine()) return;
        }
        const libs = game && CAPTURE.match ? new Map(await Promise.all(picks.map(async ([, j]) => [j, await danceLib(act(j))]))) : null;   // (0.91: the game's dances, to match the moves to)
        const beat = game && !isPhoto ? await videoBeats(MV.url) : null;   // (1.05: on the beat, as music videos are)
        if (!mine()) return;
        const beatFrames = n => beat?.beats ? beat.beats.filter(b => b >= from && b <= from + (n - 1) * step).map(b => Math.round((b - from) / step)) : null;
        // (1.00: copied together, so two people dancing as a couple can share one of the game's partner dances)
        const together = await copyTogether(picks.map(([k, j]) => { const pts = cleanTrack(use.get(k)); if (libs?.get(j)) pts.lib = libs.get(j); if (beatFrames(pts.length)?.length) pts.beats = beatFrames(pts.length); return {pts, track: use.get(k), make: p2 => motionFrom(act(j), p2, feet, true, false, details.get(k) || null, null, game ? "game" : "")}; }));
        if (!mine()) return;
        const made = picks.map(([k, j], q) => { const {report, ...mo} = together[q]; return [j, {...mo, at: at0, name: `${name}, person ${k + 1}`.slice(0, 120), src: ""}]; });   // (the report stays in the page, not in the scene)
        // (0.28) the scene's limit on copied movement (as the tracker checks it when saving: MAX_SCENE_MOTION), checked
        // now rather than when the scene saves; fingers and the face make each copy bigger
        const size = mo => mo ? mo.q.length + (mo.face ? mo.face.v.length : 0) : 0, mine2 = new Set(made.map(([j]) => j));
        if (isPhoto) return usePose(made, picks, lightT);
        const keepOld = !!body.querySelector("#scMvAfter")?.value;   // (0.34: after their movement, it's kept too)
        if (S.actors.reduce((t, a, j) => t + (mine2.has(j) && !keepOld ? 0 : copiedMoves(a.rec).reduce((u, m) => u + size(m), 0)), 0) + made.reduce((t, [, mo]) => t + size(mo), 0) > MAX_SCENE_MOTION) {
          toast("Couldn't use this movement: the scene would hold too much copied movement. Use a shorter part, fewer people or untick hands and face, then try again.", true);
          return;
        }
        // (0.34) after what they have: every pick starts at the same moment (the latest end among them, so people
        // copied together stay in step), each carrying on from where their own last movement left them
        let at = at0;
        if (keepOld) {
          const chains = made.map(([j]) => copiedMoves(simRec(j)));
          if (chains.some(c => c.length >= 8)) { toast("Couldn't put this after it: a Sim can have up to 8 movements. Try Replace it.", true); return; }
          const start = Math.max(0, ...chains.filter(c => c.length).map(c => moveEnd(c.at(-1))));
          if (start + dur > 60.001) { toast("Couldn't put this after it: it would end after 60 seconds, the timeline's longest. Use a shorter part, or Replace it.", true); return; }
          at = Math.round(start * 100) / 100;
          made.forEach(([j, m], q) => {
            m.at = at;
            const have = chains[q];
            if (!have.length) return;   // (no movement yet: this is their first, at the shared start)
            const last = have.at(-1), n = last.lift.length, T = last.turn[n - 1] / 1000, X = last.x?.[n - 1] || 0, Y = last.y?.[n - 1] || 0, c = Math.cos(T), s2 = Math.sin(T);
            const t0 = m.turn[0];   // (0.55: the turn starts as the person faces the camera; after a movement it carries on from where that one left them)
            m.turn = m.turn.map(v => Math.max(-63000, Math.min(63000, Math.round(v - t0 + T * 1000))));
            const xs = m.x || m.lift.map(() => 0), ys = m.y || m.lift.map(() => 0);
            if (X || Y || m.x) { m.x = xs.map((v, f) => Math.max(-100000, Math.min(100000, Math.round(X + c * v - s2 * ys[f])))); m.y = ys.map((v, f) => Math.max(-100000, Math.min(100000, Math.round(Y + s2 * v + c * ys[f])))); }
            m.after = true;
          });
        }
        // (0.20) the camera copied from the framing of the person this was opened for (else the first chosen); when the
        // camera goes round them, their turning is the camera's and the others turn by what's left of theirs
        let camtrack = null;
        if (body.querySelector("#scMvCam")?.checked) {
          const orbit = !!body.querySelector("#scMvOrbit")?.value, leadPick = picks.find(([, j]) => j === i) || picks[0], leadM = made.find(([j]) => j === leadPick[1])[1];
          camtrack = {...cameraFrom(use.get(leadPick[0]).f, MV.frames, leadM, orbit, at, act(leadPick[1])), name: name.slice(0, 120)};
          if (orbit) {   // (the camera goes round them: travel is left out, as it was added up in the turned frame)
            const base = leadM.turn.slice();
            for (const [, m] of made) { m.turn = m.turn.map((v, f) => Math.max(-63000, Math.min(63000, v - (base[f] || 0)))); delete m.x; delete m.y; }
          }
        }
        MV.used = true;
        S.refVideo && S.refVideo.url !== MV.url && URL.revokeObjectURL(S.refVideo.url);
        S.refVideo = {url: MV.url, from, at, speed: step * MOTION_FPS, who: made.map(([j]) => S.scene.sims[j].guid)};   // (0.34: at, where this video's movement starts)
        const kept = isPhoto ? null : {id: srcId || "", from: Math.round(from * 1000) / 1000, at: Math.round(at * 1000) / 1000, speed: Math.round(step * MOTION_FPS * 1000) / 1000, who: [...S.refVideo.who]};   // (0.47)
        S.refVideo.id = kept?.id || "";
        if (kept) REF_LOCAL.set(kept, S.refVideo);
        closeDialog();
        const where = layoutFrom(picks);
        const lastEnd = Math.max(at + dur, ...made.map(([, m]) => moveEnd(m)));
        await change(["bg", ...made.map(([j]) => "s" + j)], () => {
          for (const [j, m] of made) {
            const {after: was, ...mm} = m;
            if (was) simRec(j).more = [...(simRec(j).more || []), mm];
            else { simRec(j).motion = mm; delete simRec(j).more; }
          }
          if (tl().len < lastEnd) tl().len = LENGTHS.find(x => x >= lastEnd) || 60;
          for (const [j, pl] of where) Object.assign(simRec(j).place, pl);   // (0.31: placed as they stood)
          if (lightT) { S.scene.lighttrack = {at, fps: MOTION_FPS, v: lightT.flat()}; S.scene.light = "copied"; }   // (0.32: lit as the video is, as it changes)
          if (camtrack) S.scene.camtrack = camtrack;
          if (kept) S.scene.refvideo = kept;   // (a photo has no video to keep)
        });
        if (kept && !kept.id && srcFile && srcFile.size <= REF_KEEP_MAX) {   // (0.47: sent while the player carries on; the scene says which once it's there)
          const ref = S.refVideo;
          sendVideo(srcFile, null, () => !S.open).then(id => {
            if (!id) return;
            kept.id = id; ref.id = id; srcId ||= id;
            if (S.open && S.scene.refvideo === kept) { S.dirty = true; sideAndTop(); }   // (now kept with the scene: Save keeps it)
          }).catch(() => {});
        }
        S.anim = true; S.time = at; scrub(at); sideAndTop(); onResize();
        toast(made.length > 1 ? "Their movement is on the timeline" : "The movement is on the timeline");
      };
      box.querySelector("#scMvFile").onclick = () => fin.click();
      box.addEventListener("dragover", e => { if ([...(e.dataTransfer?.items || [])].some(x => x.kind === "file")) { e.preventDefault(); box.classList.add("sc-drop"); } });
      box.addEventListener("dragleave", e => { if (!box.contains(e.relatedTarget)) box.classList.remove("sc-drop"); });
      const layer = $("#scDialog"), guard = e => { if (!box.isConnected) { layer.removeEventListener("dragover", guard); layer.removeEventListener("drop", guard); return; } if (!box.contains(e.target)) e.preventDefault(); };
      layer.addEventListener("dragover", guard); layer.addEventListener("drop", guard);   // (a drop beside the dialog doesn't open the file in the tab)
      box.addEventListener("drop", e => {
        const f = e.dataTransfer?.files?.[0];
        box.classList.remove("sc-drop");
        if (!f) return;
        e.preventDefault();
        if (!/^video\//.test(f.type) && !/\.(mp4|webm|mov|m4v)$/i.test(f.name) && !isImage(f)) return toast("Couldn't use that file: it isn't a video or a photo. Try an MP4 or a JPEG.", true);
        openFile(f);
      });
      const isImage = f => /^image\//.test(f.type) || /\.(jpe?g|png|webp)$/i.test(f.name);
      const openFile = f => { const nm = f.name.replace(/\.[^.]+$/, "").slice(0, 80); if (isImage(f)) openPhoto(f, nm || "A photo"); else { open(URL.createObjectURL(f), nm || "A video"); srcFile = f; srcId = ""; } };
      fin.onchange = () => { const f = fin.files[0]; fin.value = ""; if (f) openFile(f); };
      box.querySelector("#scMvGet").onclick = async e => {
        const url = box.querySelector("#scMvUrl").value.trim(), b = e.currentTarget;
        if (!url) return box.querySelector("#scMvUrl").focus();
        b.disabled = true; body.innerHTML = `<p class="hint">Getting the video…</p>`;
        try {
          const got = await api("/api/studio/video/fetch", {url});
          const r = await fetch(`/api/studio/video?id=${got.id}`);
          if (!r.ok) throw new Error("the tracker didn't send it");
          if (mine()) { srcFile = null; srcId = got.id; } if (mine()) open(URL.createObjectURL(await r.blob()), (((n) => { try { return decodeURIComponent(n); } catch { return n; } })(url.split(/[?#]/)[0].split("/").pop() || "") || "A video").replace(/\.[^.]+$/, "").slice(0, 80));
        } catch (err) {
          if (!mine()) return;
          const why = lc(String(err.message || "the tracker didn't answer")).replace(/\.$/, "");
          body.innerHTML = `<p class="err">Couldn't get that video: ${esc(why)}.${/choose it instead/.test(why) ? "" : " Try again."}</p>`;
        }
        finally { b.disabled = false; }
      };
      if (restore) open(restore.url, restore.name, restore);
    });
  }
  // (0.47) a video file to the tracker in pieces of about 3 MB: its id, or "" if stopped (off() says when)
  const REF_KEEP_MAX = 60e6;   // (a video from this PC is kept with the scene up to this size: 60 MB)
  const REF_LOCAL = new WeakMap();   // (a copy made in this visit -> its video as played then: Undo and Redo bring it back)
  async function sendVideo(file, say, off) {
    const PART = 2_900_000, parts = Math.max(1, Math.ceil(file.size / PART));
    let token, id = "";
    for (let k = 0; k < parts; k++) {
      if (off?.()) return "";
      say?.(Math.round(100 * k / parts));
      const buf = new Uint8Array(await file.slice(k * PART, (k + 1) * PART).arrayBuffer());
      let bin = ""; for (let q = 0; q < buf.length; q += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(q, q + 0x8000));
      const got = await api("/api/studio/video/part", {...(token ? {token} : {}), index: k, data: btoa(bin), last: k === parts - 1});
      token = got.token; if (got.id) id = got.id;
    }
    return id;
  }
  // (0.47) a scene opened with a kept video: fetched from the tracker once, to play beside the Sims again
  async function refVideoLoad() {
    const want = S.scene.refvideo, local = want && REF_LOCAL.get(want);
    const drop = () => { if (S.refVideo?.fetched) URL.revokeObjectURL(S.refVideo.url); S.refVideo = null; };   // (only one fetched here is let go: this visit's own stay with their copy)
    if (local) { if (S.refVideo !== local) { drop(); S.refVideo = local; } return; }
    if (S.refVideo && (S.refVideo.id || "") !== (want?.id || "")) drop();   // (another scene's, or one undone: not shown)
    if (!want?.id || S.refVideo?.id === want.id || S.refAsking === want.id || S.refGone?.has(want.id)) return;
    S.refAsking = want.id;
    try {
      const r = await fetch(`/api/studio/video?id=${want.id}`);
      if (!r.ok || !(r.headers.get("Content-Type") || "").startsWith("video/")) throw new Error("gone");
      const url = URL.createObjectURL(await r.blob());
      if (!S.open || S.scene.refvideo !== want) { URL.revokeObjectURL(url); return; }
      if (S.refVideo?.fetched) URL.revokeObjectURL(S.refVideo.url);
      S.refVideo = {url, fetched: true, id: want.id, from: want.from, at: want.at, speed: want.speed, who: [...want.who]};
    } catch { (S.refGone ||= new Set()).add(want.id); }   // (the tracker keeps the last five videos: an older one may be gone)
    finally { if (S.refAsking === want.id) S.refAsking = ""; }
  }
  // (the video beside the Sim while the timeline plays: copied in this visit, or kept with the scene)
  const refMotion = me => { const m = me.who.find(a => S.refVideo?.who.includes(a.rec.guid) && a.rec.motion)?.rec.motion; return m && S.refVideo?.at !== undefined ? {...m, at: S.refVideo.at} : m; };   // (0.34: where its own movement starts)
  function refVideoStart(me, at) {
    const R = S.refVideo, st = $("#scStage"), m = refMotion(me);
    if (!R || !st || !m) return;
    const v = document.createElement("video");
    v.className = "sc-refvid"; v.muted = true; v.playsInline = true; v.src = R.url; v.setAttribute("aria-hidden", "true");
    st.appendChild(v); me.refVid = v;
    const t = R.from + Math.max(0, at - m.at) * R.speed;
    v.addEventListener("loadedmetadata", () => { v.currentTime = t; v.playbackRate = R.speed; if (at >= m.at) v.play().catch(() => {}); }, {once: true});
  }
  function refVideoAt(me, at, jumped) {
    const v = me.refVid, R = S.refVideo, m = refMotion(me);
    if (!v || !R || !m || !v.duration) return;
    const want = R.from + (at - m.at) * R.speed;
    if (at < m.at) { if (!v.paused) v.pause(); if (jumped) v.currentTime = R.from; return; }
    if (jumped || Math.abs(v.currentTime - want) > 0.35) v.currentTime = want;
    if (v.paused && want < v.duration) v.play().catch(() => {});
  }

  const tl = () => (S.scene.timeline ||= {len: 4, loop: true, alive: true});
  const LENGTHS = [2, 4, 6, 8, 10, 15, 20, 30, 45, 60];
  const keysOf = i => simRec(i)?.keys || [];
  const ease = w => w * w * (3 - 2 * w);
  function poseAt(a, at) {
    const len = tl().len, keys = (a.rec.keys || []).filter(k => a.sk && k.q.length === a.sk.q.length && k.at <= len);   // (poses past a shortened end wait there)
    if (!keys.length) return null;
    const loop = tl().loop && keys.length > 1;
    let k0 = keys[keys.length - 1], k1 = keys[0], w = 0;
    if (keys.length === 1 || (!loop && at <= keys[0].at)) { k0 = k1 = keys[0]; }
    else if (!loop && at >= k0.at) { k1 = k0; }
    else {
      const next = keys.findIndex(k => k.at > at);
      if (next > 0) { k0 = keys[next - 1]; k1 = keys[next]; w = (at - k0.at) / Math.max(1e-6, k1.at - k0.at); }
      else {   // (round the end of the loop: from the last pose back to the first)
        const span = len - k0.at + k1.at, d = at >= k0.at ? at - k0.at : len - k0.at + at;
        w = d / Math.max(1e-6, span);
      }
    }
    w = ease(Math.min(1, Math.max(0, w)));
    const sk = M.copySk(a.sk);
    sk.q = k0.q.map((q, b) => M.slerp(q, k1.q[b], w));
    sk.t = k0.t.map((t, b) => t.map((c, j) => c + (k1.t[b][j] - c) * w));
    const p0 = k0.place, p1 = k1.place, dt = M.wrap((p1.turn || 0) - (p0.turn || 0));
    return {sk, place: {x: p0.x + (p1.x - p0.x) * w, y: p0.y + (p1.y - p0.y) * w, turn: (p0.turn || 0) + dt * w}};
  }
  // breathing (ours): the chest rising and falling about every 3.6 seconds, a degree or so
  function breathe(sk, at, phase) {
    const b = Math.sin(2 * Math.PI * (at / 3.6 + phase));
    for (const [n, amt] of [["spine1", 0.6], ["spine2", 0.9], ["l_clavicle", 0.5], ["r_clavicle", 0.5]]) {
      const i = sk.at[n];
      if (i !== undefined) sk.q[i] = M.qmul(sk.q[i], M.axisQ([1, 0, 0], -b * amt * deg));
    }
  }
  // blinking (ours): eyes closed for 0.15 s, every 2 to 6 seconds, at each Sim's own times. (1.05) The times come from
  // the Sim's own id, so a Sim blinks at the same moments every time a scene or music video is made (it was a new
  // draw each time the scene opened); two of the same Sim in a scene differ by their place in it.
  const blinkSeed = a => { let h = 0x811C9DC5; for (const c of `${a.rec?.guid || a.rec?.photo || a.sim?.guid || ""}|${S.actors.indexOf(a)}`) { h ^= c.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return h % 100000 / 100; };
  function blinkAt(a, at) {
    a.blinks ||= {seed: blinkSeed(a)};
    const rnd = n => { const x = Math.sin(a.blinks.seed + n * 12.9898) * 43758.5453; return x - Math.floor(x); };
    let t = rnd(0) * 3, n = 1;
    while (t + 0.15 < at) { t += 2 + 4 * rnd(n++); if (n > 500) break; }
    const d = at - t;
    return d >= 0 && d < 0.15 ? Math.sin(Math.PI * d / 0.15) : 0;
  }
  // a Sim as they are at this moment of the timeline: their pose and place there, plus breathing and blinking
  function showAt(a, at, alive) {
    if (a.slot === undefined || !a.sk || !S.view) return;
    const got = poseAt(a, at);
    let sk = moved(a, got ? got.sk : M.copySk(a.sk), at);
    if (got) Object.assign(a.rec.place, got.place);
    const look = a.rec.look ? looking({...a, sk}) : sk;
    sk = look;
    a.blinks ||= {seed: blinkSeed(a)};
    if (alive && !isPet(a)) breathe(sk, at, a.blinks.seed % 1);
    const bones = M.bonesOf(sk, M.world(sk));
    S.view.poseActor(a.slot, bones);
    const w = {...(faceWeights(a) || {}), ...(movedFace(a, at) || {})};   // (0.28: a face copied from a video, over the expression)
    const bl = alive && !isPet(a) ? blinkAt(a, at) : 0;
    // (0.30) where they look: the copied face's gaze, else towards what they look at
    const gz = a.rec.look && !isPet(a) ? eyesAt(a, sk) : [0, 0];
    if (w.look_x !== undefined || w.look_y !== undefined) { gz[0] = w.look_x || 0; gz[1] = w.look_y || 0; delete w.look_x; delete w.look_y; }
    S.view.gaze?.(a.slot, gz[0], gz[1]);
    const face = withLips(bl ? {...w, l_eye: Math.max(w.l_eye || 0, bl), r_eye: Math.max(w.r_eye || 0, bl)} : (Object.keys(w).length ? w : null), a, at);
    S.view.express(face, a.slot);
    a.shown = {sk, bones, face};   // (as a pair animation's: Photo draws what's shown)
  }
  // moving the time along by hand: the Sims with poses on the timeline take that moment's pose, ready to change
  function scrub(at) {
    S.time = Math.max(0, Math.min(tl().len, at));
    const ca = camTrackAt(S.time) || camAt(S.time); if (ca) Object.assign(cam(), ca, {pan: [...ca.pan], yaw: M.wrap(ca.yaw), cas: null});   // (the camera as it is at that moment; a copied orbit's turns brought back within one round; B: camera points use the usual lens)
    for (const a of S.actors) {
      const got = poseAt(a, S.time);
      if (!got) continue;
      a.sk = got.sk; Object.assign(a.rec.place, got.place); a.shown = null;
      posed(a); express(a);
    }
    if (S.anim) for (const a of S.actors) if (a.rec.motion && a.sk) showAt(a, S.time, false);   // (as their copied movement has them)
    draw(); timeBar();
  }
  async function playTimeline(record = false) {
    if (S.soundWait) { S.soundWait.off = true; return; }   // (pressed again while the sounds load: not played)
    if (!S.view || S.playing) return;
    if (record && !await spaceFor(300, "this video")) return;
    if (record) S.time = 0;
    const wait = S.soundWait = {off: false};
    let bufs;
    try { bufs = await soundsReady(S.actors.filter(a => a.slot !== undefined && a.sk)); } finally { S.soundWait = null; }
    if (wait.off || !S.view || S.playing || !S.open) return;
    const who = S.actors.filter(a => a.slot !== undefined && a.sk);
    const len = tl().len, alive = tl().alive;
    const me = S.playing = {who, raf: 0, timeline: true, record: null, bufs, nodes: [], lips: new Map(), dest: null};
    if (!record && !tl().loop && S.time >= len - 0.01) S.time = 0;   // (played to the end: from the start again)
    if (record) {
      try {
        let stream = recordFrom().captureStream(30);
        const chunks = [], voiced = bufs.size > 0;
        if (voiced) {   // (the Sims' sounds mixed into the video)
          me.dest = SND.ctx.createMediaStreamDestination();
          stream = new MediaStream([...stream.getVideoTracks(), ...me.dest.stream.getAudioTracks()]);
        }
        const rt = recType(voiced);
        const rec = new MediaRecorder(stream, {mimeType: rt.mime});
        rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
        rec.onstop = () => {
          if (!chunks.length) { S.err = "Couldn't record a video: the browser stopped the recording. Try again."; sideAndTop(); return; }   // (0.33)
          const a = document.createElement("a");
          a.href = URL.createObjectURL(new Blob(chunks, {type: rt.type}));
          a.download = `${(sceneTitle() || "Scene").replace(/[^\p{L}\p{N} .'-]/gu, "")} animation.${rt.ext}`;
          document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(a.href), 4000);
          toast("Saved to your Downloads folder");
        };
        rec.start(); me.record = rec;
      } catch (e) { S.playing = null; me.dest = null; S.err = typeof MediaRecorder === "undefined" ? "Couldn't record a video: this window can't record one. Photo still works." : `Couldn't record a video: ${(e.message || "the recording didn't start").replace(/\.$/, "")}. Try again.`; return sideAndTop(); }
    }
    const start = performance.now() - (record ? 0 : S.time * 1000);
    let turn = -1;
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      let at = (now - start) / 1000;
      const end = at >= len && (record || !tl().loop);
      const round = Math.floor(at / len);
      at = end ? len : at % len;
      if (round !== turn && !end) { refVideoAt(me, at, turn >= 0); turn = round; soundsFrom(me, at); }   // (the sounds again at each turn of the loop)
      else refVideoAt(me, at, false);
      const c = S.playCam = camTrackAt(at) || camAt(at) || cam();   // (before the Sims: one looking at the camera follows it)
      for (const a of who) showAt(a, at, alive);
      S.time = at;
      lightUp(S.view);   // (0.32: copied lighting changes as it plays; 3.3: the game's, and the weather)
      const t0 = performance.now();
      if (record || !S.gameFront) {
        S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);
        if (!record) frameTime(performance.now() - t0);   // (0.33: Auto quality; a recording keeps its quality)
      }
      timeBar(true);
      if (end) { stopPlay(); return; }
      me.raf = requestAnimationFrame(tick);
    };
    place(); sideAndTop(); timeBar();
    refVideoStart(me, S.time);
    me.raf = requestAnimationFrame(tick);
  }
  // this moment's pose for the Sims selected (everyone with a pose on the timeline, if no one is)
  async function setKey() {
    const si = selSims().length ? selSims() : S.actors.map((_, i) => i).filter(i => keysOf(i).length);
    if (!si.length) return toast("Select the Sims to give a pose at this moment.");
    const at = Math.round(S.time * 100) / 100;
    const adds = si.filter(i => !keysOf(i).some(k => Math.abs(k.at - at) < 0.05));   // (the rest only change a pose they have)
    if (adds.some(i => keysOf(i).length >= 30)) return toast("A Sim can have up to 30 poses on the timeline.", true);
    if (S.scene.sims.reduce((n, r) => n + (r.keys || []).length, 0) + adds.length > 200) return toast("A scene can have up to 200 poses on its timeline.", true);
    await change(si.map(i => "s" + i), () => {
      for (const i of si) {
        const a = act(i), r = simRec(i);
        if (!a?.sk) continue;
        const key = {at, q: a.sk.q.map(q => q.map(c => Math.round(c * 1e5) / 1e5)), t: a.sk.t.map(t => t.map(c => Math.round(c * 1e5) / 1e5)), place: {...r.place}};
        r.keys = [...keysOf(i).filter(k => Math.abs(k.at - at) >= 0.05), key].sort((x, y) => x.at - y.at);
      }
    });
    timeBar(); sideAndTop();
  }
  async function dropKey() {
    const at = S.time, si = (selSims().length ? selSims() : S.actors.map((_, i) => i)).filter(i => keysOf(i).some(k => Math.abs(k.at - at) < 0.05));
    if (!si.length) return;
    await change(si.map(i => "s" + i), () => { for (const i of si) simRec(i).keys = keysOf(i).filter(k => Math.abs(k.at - at) >= 0.05); });
    timeBar(); sideAndTop();
  }
  // (0.34) the kind of video a recording is made as: MP4 (H.264, with AAC for sound) where the browser can make one,
  // as every phone, editor and website plays it; else WebM as before
  function recType(voiced) {
    const tries = voiced ? [["video/mp4;codecs=avc1.640033,mp4a.40.2", "mp4"], ["video/mp4", "mp4"], ["video/webm;codecs=vp9,opus", "webm"], ["video/webm;codecs=vp8,opus", "webm"]]
                         : [["video/mp4;codecs=avc1.640033", "mp4"], ["video/mp4", "mp4"], ["video/webm;codecs=vp9", "webm"]];   // (High profile, level 5.1: pictures as big as Studio's)
    const got = tries.find(([m]) => MediaRecorder.isTypeSupported(m)) || ["video/webm", "webm"];
    return {mime: got[0], ext: got[1], type: got[1] === "mp4" ? "video/mp4" : "video/webm"};
  }
  // the bar under the picture while Animate is on
  function timeBar(onlyTime = false) {
    const el = $("#scTime"); if (!el) return;
    el.hidden = !S.anim;
    if (!S.anim) return;
    const T = tl(), playing = !!S.playing?.timeline, fmt = x => x.toFixed(1) + " s";
    if (onlyTime && el.firstChild) {
      const r = $("#scTimeAt"); if (r) r.value = S.time;
      const o = $("#scTimeNow"); if (o) o.textContent = `${fmt(S.time)} of ${T.len} s`;
      return;
    }
    const si = selSims(), shownKeys = (si.length ? si : S.actors.map((_, i) => i)).flatMap(i => keysOf(i).map(k => k.at)).filter(at => at <= T.len);
    const here = shownKeys.some(at => Math.abs(at - S.time) < 0.05), camHere = camKeys().some(k => Math.abs(k.at - S.time) < 0.05);
    el.innerHTML = `<button type="button" class="btn small primary" id="scTPlay"${S.playing && !playing ? " disabled" : ""}>${playing ? "Stop" : "Play"}</button>`
      + `<div class="sc-tline"><input type="range" id="scTimeAt" min="0" max="${T.len}" step="0.05" value="${S.time}" aria-label="Moment on the timeline"${playing ? " disabled" : ""}>`
      + `<div class="sc-tkeys" aria-hidden="true">${[...new Set(shownKeys)].map(at => `<i style="left:${(100 * at / T.len).toFixed(2)}%"></i>`).join("")}`
      + camKeys().filter(k => k.at <= T.len).map(k => `<i class="cam" style="left:${(100 * k.at / T.len).toFixed(2)}%"></i>`).join("") + `</div></div>`
      + `<output id="scTimeNow">${fmt(S.time)} of ${T.len} s</output>`
      + `<label class="sc-check"><input type="checkbox" id="scTLoop"${T.loop ? " checked" : ""}${playing ? " disabled" : ""}> Loop</label>`
      // (0.23) the second row: what's used most, then More for the rest
      + `<div class="sc-trow"><button type="button" class="btn small" id="scTKey" title="Keep the selected Sims' pose at this moment"${playing ? " disabled" : ""}>${here ? "Change this pose" : "Pose here"}</button>`
      + `<button type="button" class="btn small" id="scTCam" title="Keep the view as it is now at this moment"${playing ? " disabled" : ""}>${camHere ? "Change camera point" : "Camera point here"}</button>`
      + `<button type="button" class="btn small" id="scTRec" title="Play it once and save it as a video"${S.playing ? " disabled" : ""}>Record a video</button>`
      + `<span class="sc-gap"></span>`
      + menu("scTMore", "More", "Length, breathing, and taking poses off",
          `<label class="sc-tfield sc-mrow">Length <select id="scTLen"${playing ? " disabled" : ""}>${LENGTHS.map(n => `<option value="${n}"${n === T.len ? " selected" : ""}>${n} s</option>`).join("")}</select></label>`
          + `<label class="sc-check sc-mrow" title="Breathing and blinking while it plays"><input type="checkbox" id="scTAlive"${T.alive ? " checked" : ""}${playing ? " disabled" : ""}> Breathing and blinking</label>`
          + `<button type="button" class="sc-mi" id="scTDrop" title="Take this moment's pose off the timeline"${here && !playing ? "" : " disabled"}>Remove this pose</button>`
          + `<button type="button" class="sc-mi" id="scTCamDrop"${camHere && !playing ? "" : " disabled"}>Remove this camera point</button>`
          + (S.scene.camtrack ? `<button type="button" class="sc-mi" id="scTCamTrackOff" title="The camera stops following the video's moves"${playing ? " disabled" : ""}>Remove the copied camera</button>` : "")) + `</div>`;
  }

  function shell() {
    if (S.view) { S.view.close(); S.view = null; }   // (its canvas goes with the old window: made again on the new one)
    S.viewKey = ""; S.viewSize = "";
    let el = $("#studioScene");
    if (!el) {
      el = document.createElement("div");
      el.id = "studioScene"; el.className = "studio-scene"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-labelledby", "scTitle");
      document.body.appendChild(el);
    }
    // (Part 7) the list of what's in the scene lives in the top bar's In the scene menu; the panel on the right is
    // always there (under the picture in a narrow window)
    el.innerHTML = `<header class="sc-top" id="scTop"></header>`
      + `<div class="sc-body">`
      + `<main class="sc-mid"><div class="sc-stage" id="scStage"><canvas id="scCv" tabindex="0" aria-label="The scene. Drag to look round or move, right-drag or Shift+drag to slide the view, scroll to zoom. The ? key lists every key."></canvas>`
      + `<div id="scFrame" class="sc-frame" hidden aria-hidden="true"><i></i><i></i><i></i><i></i></div><div id="scLotMark" class="sc-lotmark" hidden aria-hidden="true"></div><canvas id="scFx" class="sc-fx" hidden aria-hidden="true"></canvas><div id="scCaps" class="sc-caps"></div><svg id="scGizmo" class="sc-gizmo" tabindex="0" role="group" hidden></svg><div id="scHandles" class="f3d-handles"></div><div class="sc-busy" id="scBusy" hidden></div><div class="sc-empty" id="scEmpty" hidden></div></div>`
      + `<div class="sc-time" id="scTime" role="group" aria-label="Timeline" hidden></div>`
      + `<p class="sc-hint" id="scHint" aria-live="polite"></p></main>`
      + `<aside class="sc-right" id="scRight" aria-label="Selected"></aside></div>`
      + `<div class="sc-dialog" id="scDialog" hidden></div>`;
    el.hidden = false;
    document.body.classList.add("studio-scene-open");
  }
  function render() {
    if (!S.open || !$("#studioScene")) return;
    const fresh = build();
    if (!fresh) S.actors.forEach(a => { if (!a.shown) { posed(a); express(a); } });
    $("#scCv") && ($("#scCv").style.background = f3dBackdropCss(backdropStops()));
    if (fresh || S.view) draw();
    frame();
    sideAndTop();
  }
  function sideAndTop() {
    if (!S.open) return;
    top(); right(); hint(); timeBar();
    const empty = $("#scEmpty");
    if (empty) {
      const none = !S.scene.sims.length && !S.scene.items.length;
      if (!none || S.busy) hideEmpty(); else empty.hidden = false;
      if (none && !empty.querySelector("[data-sc-add]")) empty.innerHTML = `<p><b>An empty scene.</b> Add Sims, pets and furniture with Add…, or open a saved scene.</p>`
        + `<div class="sc-tools"><button type="button" class="btn primary" data-sc-add="any">Add…</button><button type="button" class="btn" data-sc-open-dlg>Open a scene</button></div>`;
    }
    place();
  }
  const btn = (id, label, tip, extra = "", cls = "") => `<button type="button" class="btn small${cls ? " " + cls : ""}" id="${id}" title="${esc(tip)}"${extra}>${label}</button>`;
  // (0.23, Part 7) one row: In the scene, the tools, Undo and Redo, View, Copy from a video, Timeline, Save picture,
  // File, More and Close. A menu stays open across redraws (S.menu) and closes on a choice, a click elsewhere or
  // Escape. cls "sc-wide": left out of a narrow window, where More has it instead ("sc-narrow")
  const menu = (id, label, tip, items, cls = "") => `<div class="sc-menu${cls ? " " + cls : ""}"><button type="button" class="btn small sc-menu-btn" id="${id}" data-sc-menu="${id}" aria-expanded="${S.menu === id}" aria-controls="${id}Pop" aria-haspopup="true" title="${esc(tip)}">${label}</button>`
    + `<div class="sc-menu-pop" id="${id}Pop"${S.menu === id ? "" : " hidden"}>${items}</div></div>`;
  const mi = (attrs, label, tip) => `<button type="button" class="sc-mi" ${attrs} title="${esc(tip)}">${label}</button>`;
  // (a menu closed where it is, nothing else drawn again: a list the player just opened elsewhere stays open)
  function closeMenus() {
    S.menu = "";
    document.querySelectorAll("#studioScene .sc-menu-pop").forEach(p => { p.hidden = true; });
    document.querySelectorAll("#studioScene [data-sc-menu]").forEach(b => b.setAttribute("aria-expanded", "false"));
  }
  function top() {
    const t = $("#scTop"); if (!t) return;
    const fid = t.contains(document.activeElement) ? document.activeElement.id : "";
    queueMicrotask(() => { if (fid && !t.contains(document.activeElement)) t.querySelector("#" + CSS.escape(fid))?.focus({preventScroll: true}); });
    const n = S.scene.sims.length + S.scene.items.length, qual = store.get("scQuality", "auto");
    const views = VIEWS.map(([k, nm, tip]) => mi(`data-sc-view="${k}"`, k === "fit" ? "Fit everyone in" : nm, tip)).join("") + mi(`data-sc-view="reset"`, "Starting view", "Back to the starting view (Home)")
      + mi(`data-sc-follow="1" aria-pressed="${!!S.follow}"`, S.follow ? "Stop following" : "Follow the selected Sim", "The camera stays on them as they move");
    const file = (ids = true) => mi(ids ? `id="scSave"` : `data-sc-do="scSave"`, "Save scene", "Keep this scene to open again later (Ctrl+S)")
      + mi(`${ids ? `id="scSaveNew"` : `data-sc-do="scSaveNew"`}${S.id ? "" : " disabled"}`, "Save as a new scene", "Keep a copy under another name; this one stays")
      + mi(ids ? `id="scOpen"` : `data-sc-do="scOpen"`, "Open or start a scene", "Open a saved scene, or start a new one");
    t.innerHTML = `<h2 class="sc-title" id="scTitle">${esc(sceneTitle())}${S.dirty && S.id ? ` <small>changed</small>` : ""}</h2>`
      + menu("scListMenu", `In the scene (${n})`, "The Sims and furniture in this scene, and Add…", sceneList())
      + `<div class="sc-grp sc-seg" role="group" aria-label="Tool">` + TOOLS.map(([k, nm, tip]) => `<button type="button" class="chip-btn${S.tool === k ? " on" : ""}" data-sc-tool="${k}" aria-pressed="${S.tool === k}" title="${esc(tip)}">${nm}</button>`).join("") + `</div>`
      + `<div class="sc-grp">` + btn("scUndo", "Undo", "Undo the last change (Ctrl+Z)", S.done.length ? "" : " disabled") + btn("scRedo", "Redo", "Redo what was undone (Ctrl+Y)", S.undone.length ? "" : " disabled", "sc-wide sc-midhide")
      + menu("scViewMenu", "View", "Look from the front, side or above, or fit everyone in", views, "sc-wide") + `</div>`
      + `<div class="sc-grp">` + btn("scCopy", "Copy from a video", "A dance or move, or a whole music video, onto your Sims", "", "sc-wide")
      + btn("scAnim", "Timeline", "Poses on a timeline, played back smoothly", ` aria-pressed="${S.anim}"`, "sc-wide sc-midhide")
      + btn("scPhoto", S.playing?.rec ? "Recording…" : "Save picture", "Save this picture or a video of it", S.playing?.rec ? " disabled" : "", "primary") + `</div>`
      + `<span class="sc-gap"></span>`
      + menu("scFileMenu", "File", "Save this scene, or open another", file(), "sc-wide")
      + menu("scMoreMenu", "More", "The game, quality, keys and help",
          `<div class="sc-midcopy">` + mi(`data-sc-do="scRedo"${S.undone.length ? "" : " disabled"}`, "Redo", "Redo what was undone (Ctrl+Y)")
          + mi(`data-sc-do="scAnim" aria-pressed="${S.anim}"`, S.anim ? "Hide the timeline" : "Timeline", "Poses on a timeline, played back smoothly") + `</div>`
          + `<div class="sc-narrow">` + mi(`data-sc-do="scCopy"`, "Copy from a video…", "A dance or move, or a whole music video, onto your Sims")
          + `<div class="sc-mi-head">View</div>` + views + `<div class="sc-mi-head">File</div>` + file(false) + `</div>`
          + `<div class="sc-mi-head">For the game</div>`
          + mi(`id="scGameSong"`, "Put a song in the game…", "Your own song on one of the game's radio stations")
          + mi(`id="scRecolour"`, "Make for the game…", "New colours of hair, clothes, furniture and make-up, with Undo")
          + mi(`id="scMts"`, "Add from Mod The Sims…", "An item from a Mod The Sims page, checked, with Undo")
          + mi(`id="scMade"`, "What the tracker put in the game…", "Saved Sims, songs and recolours it made, each with Undo")
          + `<div class="sc-mi-head">Quality</div>` + QUALITY.map(([k, nm]) => mi(`data-sc-quality="${k}" aria-pressed="${qual === k}"`, (qual === k ? "✓ " : "") + nm + (k === "auto" && qual === "auto" ? ` (${QUALITY.find(x => x[0] === Q.auto)[1]} now)` : ""),
            {auto: "Steps down by itself if playing can't keep up", high: "The sharpest picture, with floor shadows", balanced: "A little softer, for slower graphics", light: "Plainest and quickest: no floor shadows"}[k])).join("")
          + `<div class="sc-mi-sep"></div>` + mi(`id="scKeys"`, "Keys and help", "Every key Scene understands, and what's new (?)"))
      + `<button type="button" class="btn small sc-close" id="scClose" title="Close Scene (Esc)">Close</button>`;
  }
  // (Part 7) the In the scene menu: each Sim and piece, to select (Shift+click for several), hide or lock, and one
  // Add… for every kind of thing
  function sceneList() {
    const row = (ref, name, sub, hidden, locked, label) => `<li class="sc-item${S.sel.includes(ref) ? " on" : ""}${hidden ? " off" : ""}">`
      + `<button type="button" class="sc-pick" data-sc-pick="${ref}" aria-pressed="${S.sel.includes(ref)}"><b>${esc(name)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</button>`
      + `<button type="button" class="sc-ico" id="scHide-${ref}" data-sc-hide="${ref}" aria-pressed="${hidden}" title="${hidden ? "Show" : "Hide"} ${esc(label)}" aria-label="${hidden ? "Show" : "Hide"} ${esc(label)}">${hidden ? "Hidden" : "Hide"}</button>`
      + `<button type="button" class="sc-ico" id="scLock-${ref}" data-sc-lock="${ref}" aria-pressed="${locked}" title="${locked ? "Unlock" : "Lock"} ${esc(label)}: then it can't be moved or posed" aria-label="${locked ? "Unlock" : "Lock"} ${esc(label)}">${locked ? "Locked" : "Lock"}</button></li>`;
    const sims = S.scene.sims.map((r, i) => {
      const a = act(i);
      const sub = loading(a) ? "Getting ready…" : a.err ? (a.sim ? "Couldn't be drawn" : r.hood && r.hood !== S.scene.hood ? `Not in ${hoodLabel(r.hood)}` : "Not in this neighbourhood") : [r.age ? `${r.age} (shown younger or older)` : a.sim?.age, r.seat ? "on furniture" : "", r.hood && r.hood !== S.scene.hood ? hoodLabel(r.hood) : ""].filter(Boolean).join(" · ");   // (0.22: another neighbourhood's Sim says which)
      return row("s" + i, r.name || "A Sim", sub, r.hidden, r.locked, r.name.split(" ")[0] || "this Sim");
    }).join("");
    const items = S.scene.items.map((r, k) => row("i" + k, r.label || r.key, S.items[k]?.err ? "Couldn't be drawn" : "", r.hidden, r.locked, (r.label || "piece").toLowerCase())).join("");
    return `<div class="sc-list-pop" id="scLeft"><div class="sc-mi-head">Sims</div>` + (sims ? `<ul class="sc-items">${sims}</ul>` : `<p class="hint sc-none">None yet</p>`)
      + `<div class="sc-mi-head">Furniture</div>` + (items ? `<ul class="sc-items">${items}</ul>` : `<p class="hint sc-none">None yet</p>`)
      + `<div class="sc-mi-sep"></div><button type="button" class="sc-mi sc-add" id="scAddAny" data-sc-add="any"><b>Add…</b><small>A Sim, a household, a photo Sim, a pet or furniture</small></button>`
      + `<p class="hint sc-none">Shift+click selects several.</p></div>`;
  }
  const sec = (id, title, body, open = true) => body ? `<details class="sc-sec" data-sc-fold="${id}"${(store.get("scFolds", {})[id] ?? open) ? " open" : ""}><summary class="sc-h">${title}</summary>${body}</details>` : "";
  // (0.23) a fold inside a tab (kept open or shut as the player left it), and the selected Sim's tabs
  const fold = (id, title, body, open = true) => body ? `<details class="sc-more" data-sc-fold="${id}"${(store.get("scFolds", {})[id] ?? open) ? " open" : ""}><summary>${title}</summary>${body}</details>` : "";
  function tabsHtml(list, head = "") {
    // (a tab holding one section of its own name shows it without the fold)
    const lone = b => { const m = /^<details class="sc-sec"[^>]*><summary class="sc-h">[^<]*<\/summary>/.exec(b); return m && b.endsWith("</details>") && b.split('class="sc-sec"').length === 2 ? b.slice(m[0].length, -10) : b; };
    const first = b => /<details class="sc-sec"[^>]* open>/.test(b) ? b : b.replace(/<details class="sc-sec" data-sc-fold="([\w-]+)">/, (all, id) => store.get("scFolds", {})[id] === undefined ? all.slice(0, -1) + " open>" : all);
    const have = list.filter(([, , body]) => body).map(([k, t, body]) => [k, t, first(lone(body))]);
    if (!have.length) return "";
    const on = have.some(([k]) => k === S.rtab) ? S.rtab : have[0][0];
    // (Part 7) the selection's name and its tabs on one row where there's room
    return `<div class="sc-panhead">${head}<div class="sc-tabs" role="tablist" aria-label="Settings">` + have.map(([k, t]) => `<button type="button" role="tab" class="sc-tab${k === on ? " on" : ""}" id="scTab-${k}" data-sc-tab="${k}" aria-selected="${k === on}" aria-controls="scTabP-${k}" tabindex="${k === on ? 0 : -1}">${t}</button>`).join("") + `</div></div>`
      + have.map(([k, , body]) => `<div class="sc-tabp" role="tabpanel" id="scTabP-${k}" aria-labelledby="scTab-${k}"${k === on ? "" : " hidden"}>${body}</div>`).join("");
  }
  // (0.25) a hint is one sentence; the rest folds under "More about this" (the Words rules)
  const hintMore = (first, more) => `<div class="hint sc-hintmore">${first} <details class="sc-moreabout"><summary>More about this</summary><p>${more}</p></details></div>`;
  const field = (label, control) => `<label class="sc-field"><span>${label}</span>${control}</label>`;
  // (0.46) what a Sim holds, and in which hand
  function holdHtml(a, r, dis) {
    if (!S.heldList?.length) { heldList().then(l => { if (l.length && S.open) sideAndTop(); }); return ""; }
    const h = heldOf(r);
    return `<div class="sc-two">` + field("Holding", `<select id="scHold"${dis ? " disabled" : ""}><option value="">Nothing</option>`
        + S.heldList.map(([k, t]) => `<option value="${esc(k)}"${h?.item === k ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)
      + (h ? field("In their", `<select id="scHoldHand"${dis ? " disabled" : ""}><option value="r"${h.hand === "r" ? " selected" : ""}>Right hand</option><option value="l"${h.hand === "l" ? " selected" : ""}>Left hand</option></select>`) : "")
      + `</div>`;
  }
  const turnSlider = (id, turn, label, dis) => field("Turn", `<input type="range" id="${id}" min="-180" max="180" step="5" value="${Math.round(((turn || 0) / deg + 540) % 360 - 180)}" aria-label="${esc(label)}"${dis ? " disabled" : ""}>`);
  async function mirrorPose(from) {
    const i = selSims()[0], a = act(i);
    if (!a?.sk) return;
    a.pins = null;
    await change(["s" + i], () => { M.mirror(a.sk, a.start0, from); limit(a); });
    posed(a); draw(); sideAndTop();
  }
  function savePoseDialog() {
    const a = act(selSims()[0]);
    if (!a?.sk) return;
    dialog("Save this pose", field("Name", `<input type="text" id="scPoseName" maxlength="80" value="">`)
      + hintMore("Saved poses fit any Sim of the same age group, in any scene.", "They're kept in the tracker's data folder.")
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scPoseGo">Save pose</button></div>`, box => {
      const go = async () => {
        const name = box.querySelector("#scPoseName").value.trim();
        if (!name) { box.querySelector("#scPoseName").focus(); return toast("Give the pose a name.", true); }
        try {
          const round = x => x.map(c => Math.round(c * 1e5) / 1e5);
          await api("/api/studio/pose", {pose: {name, bones: a.sk.names, pose: {q: a.sk.q.map(round), t: a.sk.t.map(round)}}});
          savedPoses = null; closeDialog(); toast("Saved"); sideAndTop();
        } catch (e) { toast(`Couldn't save the pose: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
      };
      box.querySelector("#scPoseGo").onclick = go;
      box.querySelector("#scPoseName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(); } };
    });
  }
  function posesDialog() {
    const list = savedPoses || [], a = selSims().length === 1 ? act(selSims()[0]) : null, sig = a?.sk?.names.join();
    const can = p => sig && p.bones.join() === sig && !a.busy && !a.rec.locked && !S.playing;
    const whyNot = p => p.bones.join() !== sig ? "Made for Sims of another age group" : S.playing ? "Stop what's playing first" : a.rec.locked ? `${who(selSims()[0])} is locked` : "Wait until they're ready";
    // (Part 7, problem 10) each pose that fits the selected Sim can be used from here too
    dialog("Saved poses", list.length ? `<ul class="sc-list">` + list.map(p => `<li class="sc-row"><div><b>${esc(p.name)}</b><small>${p.bones.length} joints${sig && !can(p) && p.bones.join() !== sig ? " · for another age" : ""}</small></div>`
        + (sig ? `<button type="button" class="btn small primary" data-sc-pose-use="${p.id}"${can(p) ? "" : " disabled"} title="${esc(can(p) ? "Pose " + who(selSims()[0]) + " like this" : whyNot(p))}">Use</button>` : "")
        + `<button type="button" class="btn small sq" data-sc-pose-del="${p.id}" aria-label="Delete ${esc(p.name)}" title="Delete this saved pose">✕</button></li>`).join("") + `</ul>`
      : `<p class="hint">No saved poses yet.</p>`, box => {
      box.querySelectorAll("[data-sc-pose-use]").forEach(b => b.onclick = async () => {
        const i = selSims()[0], p2 = (savedPoses || []).find(x => x.id === b.dataset.scPoseUse);
        if (!p2 || !act(i)?.sk || !can(p2)) return;
        closeDialog();
        await usePose(i, p2);
      });
      box.querySelectorAll("[data-sc-pose-del]").forEach(b => b.onclick = async () => {
        try {
          const r = await api("/api/studio/pose/delete", {id: b.dataset.scPoseDel});
          savedPoses = (savedPoses || []).filter(p => p.id !== b.dataset.scPoseDel);
          posesDialog(); sideAndTop();
          toast("Deleted", false, 0, {action: {label: "Undo", run: () => api("/api/studio/pose", {pose: {name: r.pose.name, bones: r.pose.bones, pose: r.pose.pose}})
            .then(() => { savedPoses = null; sideAndTop(); }).catch(e => toast(`Couldn't put it back: ${e.message.replace(/\.$/, "")}. Try again.`, true))}});
        } catch (e) { toast(`Couldn't delete the pose: ${e.message.replace(/\.$/, "")}. Try again.`, true); }
      });
    });
  }
  // (0.21) the chosen joint's sliders, whichever points are shown: bend, side to side and twist (swing and twist about
  // the bone, so each moves on its own), in degrees from the body pose's start, with a number box each
  function jointHtml(a, dis) {
    const n = S.joint, i = n && a.sk?.at[n];
    if (i === undefined || i === null || !a.start0 || !jointsOf(a).some(([b]) => b === n))
      return `<p class="hint">${S.tool === "pose" ? "Click a part of the body to turn it with rings and sliders." : "Choose Pose, then click a part of the body to turn it."}</p>`;
    const pet = isPet(a), lim = pet ? null : M.limitOf(n), free = S.scene.free || pet, v = jointValues(a), L = jointLabels(n);   // (pets: no limits, ours are for people)
    const name = (pet ? PET_JOINT_NAME : JOINTS_BY_NAME)[n] || n;
    const sl = (k, label, lo, hi) => {
      const val = Math.max(lo, Math.min(hi, Math.round(v[k]))), id = "scJt" + k;
      return `<div class="field sc-jrow"><label for="${id}">${label}</label><span class="sc-jpair"><input type="range" id="${id}" min="${lo}" max="${hi}" step="1" value="${val}" data-sc-joint="${k}"${dis ? " disabled" : ""} title="Double-click to put it back">`
        + `<input type="number" class="sc-jnum" id="scJn${k}" min="${lo}" max="${hi}" step="1" value="${val}" data-sc-joint="${k}"${dis ? " disabled" : ""} aria-label="${esc(name)}: ${label} in degrees"></span></div>`;
    };
    const r = free ? 180 : (lim ? lim[0] : 90), tw = free ? 180 : (lim ? lim[1] : 90);
    const rows = lim?.hinge ? sl(0, "Bend", free ? -180 : lim.hinge[0], free ? 180 : lim.hinge[1]) : sl(0, L[0], -r, r) + sl(1, L[1], -r, r) + sl(2, L[2], -tw, tw);
    const side = /^[lr]_/.test(n) && a.sk.at[(n[0] === "l" ? "r" : "l") + n.slice(1)] !== undefined;
    return `<div class="sc-jointbox"><p class="sc-joint"><b>${esc(name)}</b></p>` + rows
      + `<div class="sc-tools"><button type="button" class="btn small" id="scJointReset" title="Put this joint back as the body pose has it (R)"${dis ? " disabled" : ""}>Reset joint</button>`
      + (side ? `<button type="button" class="btn small" id="scJointMirror" title="Turn the same joint on the other side the same way"${dis ? " disabled" : ""}>Same on the other side</button>` : "")
      + (lim?.hinge ? "" : `<button type="button" class="btn small" id="scRings" title="Rings in the joint's own directions, or the screen's (Q)">${ringsOwn() ? "Rings: the joint's own" : "Rings: the screen's"}</button>`)
      + `</div>` + (S.tool === "pose" ? `<p class="hint">${lim?.hinge ? "Drag the ring to bend it" : "Drag a ring, or the ball inside to turn it any way"}; Shift snaps to 15°.</p>` : "") + `</div>`;
  }
  // whether the Sim would topple: their middle (an average of their main joints) outside their feet, standing only
  function balanceHint(a) {
    // (Part 7, round 2: not for a baby, who lies or is held, or a pose sitting or lying on the floor)
    if (!a.sk || isPet(a) || ageCode(a) === 5 || a.rec.seat || /^(o-|c-|u-)/.test(a.rec.stance || "") || poseRest(a.sk) !== "stand") return "";
    const W = M.world(a.sk), at = b => W[a.sk.at[b]]?.t;
    const lf = at("l_foot"), rf = at("r_foot"), mid = ["pelvis", "spine1", "spine2", "neck", "head"].map(at).filter(Boolean);
    if (!lf || !rf || !mid.length) return "";
    const m = [0, 1].map(k => mid.reduce((s2, p) => s2 + p[k], 0) / mid.length);
    const x0 = Math.min(lf[0], rf[0]) - 0.12, x1 = Math.max(lf[0], rf[0]) + 0.12, y0 = Math.min(lf[1], rf[1]) - 0.1, y1 = Math.max(lf[1], rf[1]) + 0.16;
    return m[0] < x0 || m[0] > x1 || m[1] < y0 || m[1] > y1 ? "Their weight is outside their feet: standing like this, they'd fall over." : "";
  }
  // saved poses that fit this Sim's skeleton (the same bones: the same age group)
  let savedPoses = null;
  async function usePose(i, p2) {
    const a = act(i);
    if (!a?.sk || p2.bones.join() !== a.sk.names.join()) return;
    a.pins = null;
    await change(["s" + i], () => { a.sk.q = p2.pose.q.map(x => x.slice()); a.sk.t = p2.pose.t.map(x => x.slice()); limit(a); });
    posed(a); draw(); sideAndTop();
  }
  function posesHtml(a, dis) {
    if (!a.sk) return "";
    if (savedPoses === null) { savedPoses = []; api("/api/studio/poses").then(r => { savedPoses = r.poses || []; if (r.error) { S.err = r.error.replace(/\.$/, "") + ". Try again."; } if (S.open) sideAndTop(); }).catch(() => { savedPoses = null; }); }
    const sig = a.sk.names.join(), fit = savedPoses.filter(p => p.bones.join() === sig);
    return field("Saved poses", `<select id="scPoseUse"${dis ? " disabled" : ""}><option value="">${fit.length ? "Choose a saved pose…" : "None saved for this age yet"}</option>`
      + fit.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join("") + `</select>`)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scPoseSave"${dis ? " disabled" : ""}>Save this pose…</button>`
      + (savedPoses.length ? `<button type="button" class="btn small" id="scPoseList">Saved poses…</button>` : "") + `</div>`;
  }
  // (step 4) several Sims arranged: in a row, two rows, a half circle, or a family portrait (tallest at the back,
  // shortest in front, from the middle out), round where they stand now, all facing the camera
  // (G3) Sims who have died, drawn as ghosts in the game's colour for how they died (The Sims Wiki's list for The Sims 2;
  // the shades are ours). The game keeps the cause on the Sim's grave, which the tracker doesn't read, so it's chosen
  // here, old age (white) first.
  const GHOSTS = [["oldage", "Old age", "#eef4ff"], ["drowning", "Drowning", "#3d7bff"], ["fire", "Fire", "#ff4636"],
    ["electrocution", "Electrocution", "#ffe640"], ["starvation", "Starvation", "#a8d2ff"], ["fright", "Fright", "#ff8ccf"],
    ["illness", "Illness", "#46ff66"], ["satellite", "Satellite", "#ff982c"], ["flies", "Flies", "#a062ff"],
    ["cowplant", "Cowplant", "#b6e448"], ["sunlight", "Sunlight (vampire)", "#a8d2ff"], ["rally", "Rally forth", "#ffc838"],
    ["hail", "Hail", "#ff38cc"], ["wishingwell", "Wishing well", "#eef4ff"], ["murphybed", "Murphy bed", "#a8d2ff"]];
  const ghostRgb = key => { const g = GHOSTS.find(x => x[0] === key); if (!g) return null; const h = parseInt(g[2].slice(1), 16); return [(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255]; };
  const ghostOfActor = a => a?.sim?.dead && a.rec.ghost ? ghostRgb(a.rec.ghost) : null;
  const ghostAt = k => ghostOfActor(S.actors.find(x => x.slot === k));
  const LAYOUTS = [["row", "In a row"], ["rows", "Two rows"], ["arc", "Half circle"], ["family", "Rows by height"]];
  // (step 4, E6) ready-made group poses: a layout and a body pose for each Sim, from the game's own Create-a-Sim
  // idles and camera poses (face3d.STANCES), the first one each Sim's age has. A wedding puts a married couple
  // (or the first two chosen) in the middle in one of the game's couple portrait poses, the guests behind them.
  const GROUP_POSES = [["portrait", "Family portrait", "family", {back: ["neat", "nice", "photo1", "stand"], front: ["nice", "photo3", "neat", "stand"]}],
    ["wedding", "Wedding", "wedding", {back: ["nice", "neat", "photo2", "stand"], front: ["nice", "photo2", "stand"]}],
    ["team", "Team photo", "rows", {back: ["serious", "neat", "photo4", "stand"], front: ["thumbsup", "tadah", "photo6", "stand"]}],
    ["party", "Party", "arc", {back: ["waving", "tadah", "thumbsup", "photo5", "photo2", "stand"]}]];
  const GROUP_TIPS = {portrait: "Tallest at the back, everyone standing neatly", wedding: "The couple in the middle, guests behind",
    team: "Two rows: serious at the back, thumbs up in front", party: "A half circle, waving and cheering"};
  // a Sim already in the body pose chosen isn't fetched again: back to its start, as the rest of the group is
  const startAgain = i => { const a = act(i); if (a?.start && a.loaded === loadKey(a.rec)) a.sk = M.skeleton(a.start); };
  async function arrange(kind, poses = null) {
    const si = selSims().filter(i => !simRec(i).locked);
    if (si.length < 2) return;
    const height = i => { const a = act(i), h = a.sk && a.slot !== undefined && worldOf(a, "head"); return h ? h[2] : 1.6; };
    const mid = [0, 1].map(k => si.reduce((t, i) => t + [simRec(i).place.x, simRec(i).place.y][k], 0) / si.length);
    const face = -cam().yaw, c = Math.cos(face), sn = Math.sin(face), gap = 0.62;
    // places worked out facing +y (towards the starting camera), then turned to face the camera as it is now
    const out = new Map(), row = new Map();
    const lineUp = (list, y, off = 0, which = "front") => list.forEach((i, k) => { out.set(i, [(list.length - 1) * gap / 2 - k * gap + off, y]); row.set(i, which); });
    const fromMiddle = list => { const o = []; list.forEach((i, k) => { if (k % 2) o.push(i); else o.unshift(i); }); return o; };
    let pair = null, couple = "";
    if (kind === "row") lineUp(si, 0);
    else if (kind === "wedding") {
      const wed = (a, b) => (simRec(a).age || simRec(b).age) ? false
        : hoodOf(simRec(a)) === hoodOf(simRec(b)) && (whoOf(simRec(a).guid, hoodOf(simRec(a)))?.tree?.spouses || []).includes(simRec(b).guid);
      pair = si.flatMap((a, k) => si.slice(k + 1).map(b => [a, b])).find(([a, b]) => wed(a, b)) || si.slice(0, 2);
      const guests = si.filter(i => !pair.includes(i));
      couple = ["armonshoulder", "armbehindback", "kisscheek"].find(k => couplesFor(act(pair[0]), act(pair[1])).some(p => p[0] === k));
      // (the guests' faces between the couple's heads: half a place along when one would stand right behind. A
      // couple's heads are close together, so no guest stands between them; the line is moved onto their heads'
      // middle once the couple pose is on, below)
      lineUp(pair, 0); lineUp(fromMiddle([...guests].sort((a, b) => height(b) - height(a))), -0.6, (guests.length % 2) === (couple ? 1 : 0) ? gap / 2 : 0, "back");
    } else if (kind === "rows" || kind === "family") {
      const byH = kind === "family" ? [...si].sort((a, b) => height(b) - height(a)) : si;
      const back = byH.slice(0, Math.ceil(byH.length / 2)), front = byH.slice(back.length);
      // (the back row half a place along when the rows are the same length, so its faces show between the front's)
      const off = back.length === front.length ? gap / 2 : 0;
      lineUp(kind === "family" ? fromMiddle(back) : back, -0.55, off, "back"); lineUp(kind === "family" ? fromMiddle(front) : front, 0);
    } else {
      const r = Math.max(1.1, si.length * 0.32), span = Math.min(Math.PI * 0.8, si.length * 0.45);
      si.forEach((i, k) => { const t = si.length > 1 ? -span / 2 + span * k / (si.length - 1) : 0; out.set(i, [-r * Math.sin(t), r * (1 - Math.cos(t)) - r * 0.3]); row.set(i, "back"); });
    }
    const parts = si.map(i => "s" + i).concat(["bg"]);
    await change(parts, async () => {
      let n = 0;
      for (const [i, [x, y]] of out) {
        const r = simRec(i);
        const sat = !!r.seat;   // (a pose on furniture ends with the seat: they stand in the line-up)
        r.seat = null; if (/^(o-|c-)/.test(r.stance || "") || (sat && /^u-/.test(r.stance || ""))) { r.stance = ""; r.with = ""; act(i).pending = null; }
        Object.assign(r.place, {x: mid[0] + c * x - sn * y, y: mid[1] + sn * x + c * y, turn: face});
        if (!poses) continue;
        // each Sim the first pose on the list their age has, taking turns along a row so a group isn't all alike
        const list = (poses[row.get(i)] || poses.back).filter(k => k === "stand" || act(i).stage?.stances?.includes(k));
        const k = list.length > 2 ? list[n++ % (list.length - 1)] : list[0];
        if (k !== undefined) { r.stance = k === "stand" ? "" : k; r.with = ""; r.pose = null; act(i).pending = null; startAgain(i); }
      }
      // (a couple pose broken up here no longer counts as the scene's couple)
      if (!couple && S.scene.couple && !S.scene.sims.some(r => /^c-/.test(r.stance || ""))) S.scene.couple = "";
      if (couple) {
        const [i, j] = pair, a = simRec(i), b = simRec(j);
        S.scene.couple = couple;
        a.stance = `c-${couple}-a`; b.stance = `c-${couple}-b`; a.with = b.guid; b.with = a.guid; a.pose = b.pose = null;
        // (1.04) the couple on the game's marks either side of the middle, the second Sim on the first one's left
        const mx = (a.place.x + b.place.x) / 2, my = (a.place.y + b.place.y) / 2, ct = Math.cos(face), st = Math.sin(face);
        Object.assign(a.place, {x: mx + ct * GAP / 2, y: my + st * GAP / 2, turn: face});
        Object.assign(b.place, {x: mx - ct * GAP / 2, y: my - st * GAP / 2, turn: face});
        delete a.oneSpot; delete b.oneSpot;
        act(i).pending = act(j).pending = null; startAgain(i); startAgain(j);
        // (1.06 review) each half stands as made (1.04), so the couple's heads aren't either side of their middle
        // (measured for the arm on the shoulder: 0.26 m and 0.02 m to the first one's side, 0.28 m apart), and a lone
        // guest half a place along stood behind the first one's head: the guests are lined up on the middle of the
        // two heads once the couple pose is on, in the same step (one guest then 0.17 m clear of the nearer head)
        const guests = si.filter(k => k !== i && k !== j);
        if (guests.length) {
          await refresh();
          const ha = S.open && act(i) && worldOf(act(i), "head"), hb = S.open && act(j) && worldOf(act(j), "head");
          const alongOf = w => (w[0] - mid[0]) * c + (w[1] - mid[1]) * sn;
          if (ha && hb) for (const g of guests) {   // (each by their own head: a pose can lean it 0.1 m to one side)
            const r = simRec(g), hg = r && act(g) && worldOf(act(g), "head"), want = out.get(g)?.[0];
            if (!hg || want === undefined) continue;
            const by = (alongOf(ha) + alongOf(hb)) / 2 + want - alongOf(hg);
            if (Math.abs(by) < 0.6) { r.place.x += c * by; r.place.y += sn * by; }
          }
        }
      }
    });
    await refresh();
    si.forEach(i => posed(act(i))); draw();
    if (couple || poses) sideAndTop();
  }
  // several Sims selected: arranged round where they stand, and group poses (Together's Arrange them fold)
  const groupHtml = (si, open = true) => fold("group", "Arrange them", `<div class="sc-seg" role="group" aria-label="Arrange them">${LAYOUTS.map(([k, t]) => `<button type="button" class="chip-btn" data-sc-layout="${k}"${S.playing ? " disabled" : ""}>${t}</button>`).join("")}</div>`
    + `<div class="sc-seg" role="group" aria-label="Group poses">${GROUP_POSES.map(([k, t]) => `<button type="button" class="chip-btn" data-sc-group="${k}" title="${GROUP_TIPS[k]}"${S.playing ? " disabled" : ""}>${t}</button>`).join("")}</div>`
    + `<div class="sc-tools"><button type="button" class="btn small" id="scAllLook"${S.playing ? " disabled" : ""}>Everyone looks at the camera</button></div>`
    + `<p class="hint">Arranged round where they stand now, facing the camera; group poses choose body poses too, and locked Sims stay put.</p>`, open);
  // the first one's pose onto the others (the bones they share)
  const copyHtml = si => fold("copypose", "Copy a pose between them", `<div class="sc-tools sc-copy"><button type="button" class="btn small" id="scCopyPose" title="The same pose for ${esc(si.slice(1).map(who).join(", "))}"${S.playing ? " disabled" : ""}>Copy ${esc(who(si[0]))}'s pose to the others</button></div>`
    + `<p class="hint">The first one selected is copied; select them in another order to change who.</p>`, false);
  const lookSel = (r, dis) => `<select id="scLook"${dis ? " disabled" : ""}><option value="">Ahead, as posed</option><option value="camera"${r.look === "camera" ? " selected" : ""}>The camera</option>`
    + S.scene.sims.map((x, j) => [x, j]).filter(([x]) => x.guid !== r.guid).map(([x, j]) => `<option value="${esc(x.guid)}"${r.look === x.guid ? " selected" : ""}>${esc(x.kid ? x.name || who(j) : who(j))}</option>`).join("") + `</select>`;
  const andList = list => list.length < 3 ? list.join(" and ") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
  // (Part 7) the pieces On furniture can add and put a Sim on at once: a baby's crib; a sofa, bed or chair for the rest
  const ADD_SEATS = [["crib", "A crib", "crib"], ["sofa", "A sofa", "sit"], ["doublebed", "A double bed", "bed"], ["armchair", "An armchair", "sit"]];
  // (Part 7) Setting: one list for a plain colour, a picture, the player's own, a lot's picture, a room, and the
  // neighbourhood's lots (each used at once: in front of the buildings, as built, with the things on it)
  const PLAIN = ["dark", "light", "white"];
  // (read once a visit; a failure isn't kept as "no lots": it says why, with Try again, and A lot, choosing where and
  // turn… still reads them for itself)
  function lotList(again = false) {
    const h = S.scene.hood;
    if (S.lotList?.hood !== h || again) {
      const mine = S.lotList = {hood: h, lots: null, err: ""};
      api(`/api/studio/lots.json?hood=${encodeURIComponent(h)}`).then(r => { if (!Array.isArray(r?.lots)) throw new Error(r?.error || ""); mine.lots = r.lots; })
        .catch(e => { mine.err = why(e); })
        .finally(() => { if (S.open && S.lotList === mine) right(); });
    }
    return S.lotList.lots;
  }
  function settingNow() {
    const bg = S.scene.backdrop || "dark";
    return S.scene.lot ? "lot:" + S.scene.lot.id : S.scene.room ? "room" : bg.startsWith("pic:") ? "own" : bg.startsWith("lot:") ? "lotpic" : PLAIN.includes(bg) ? "plain" : "picture";
  }
  function sceneTabHtml() {
    const bg = S.scene.backdrop || "dark", booth = (S.extras || []).find(x => x.key === "photobooth"), now = settingNow(), lots = lotList();
    const pics = F3D_BACKDROPS.filter(([k]) => !PLAIN.includes(k)).concat(booth || bg === "photobooth" ? [["photobooth", "Photo booth backdrop"]] : []);
    const o = (v, t) => `<option value="${esc(v)}"${v === now ? " selected" : ""}>${esc(t)}</option>`;
    const hoodName = hoodLabel(S.scene.hood);
    const lotErr = S.lotList?.err || "";
    const lotsHere = lots?.some(l => "lot:" + l.id === now) ? lots : lots && S.scene.lot ? [...lots, {id: S.scene.lot.id, name: S.scene.lot.name || "A lot"}] : lots;
    const setting = `<select id="scSetting">` + o("plain", "A plain colour") + o("picture", "A picture: sky, garden, living room…")
      + (now === "own" ? o("own", "Your own picture") + `<option value="+pic">Another picture of your own…</option>` : `<option value="+pic">Your own picture…</option>`)
      + (now === "lotpic" ? o("lotpic", "A lot's picture") : "") + `<option value="+lotpic">A lot's picture…</option>`
      + (now === "room" ? o("room", "A room with the game's floors and walls") + `<option value="+room">Change the room…</option>` : `<option value="+room">A room with the game's floors and walls…</option>`)
      + (lotsHere === null ? `<optgroup label="Lots in ${esc(hoodName)}">${S.scene.lot ? o(now, S.scene.lot.name || "A lot") : ""}${lotErr ? "" : `<option value="" disabled>Reading the lots…</option>`}</optgroup>`
        : lotsHere.length ? `<optgroup label="Lots in ${esc(hoodName)}">${lotsHere.map(l => o("lot:" + l.id, `${l.name}${l.kind ? " · " + l.kind : ""}${l.size ? " · " + l.size : ""}`)).join("")}</optgroup>` : "")
      + `<option value="+lots">A lot, choosing where and turn…</option></select>`;
    const colour = now === "plain" ? field("Colour", `<select id="scBg">${F3D_BACKDROPS.filter(([k]) => PLAIN.includes(k)).map(([k, t]) => `<option value="${k}"${k === bg ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      : now === "picture" ? field("Picture", `<select id="scBg">${pics.map(([k, t]) => `<option value="${k}"${k === bg ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      : now === "own" || now === "lotpic" ? `<div class="sc-tools"><button type="button" class="btn small" id="${now === "own" ? "scPicAgain" : "scLotPicAgain"}">Choose another…</button></div>`
      : field(S.scene.lot ? "Sky behind the lot" : "Behind the room", `<select id="scBg">${F3D_BACKDROPS.map(([k, t]) => `<option value="${k}"${k === bg ? " selected" : ""}>${t}</option>`).join("")}${booth || bg === "photobooth" ? `<option value="photobooth"${bg === "photobooth" ? " selected" : ""}>Photo booth backdrop</option>` : ""}${isPicture(bg) ? `<option value="${esc(bg)}" selected>${bg.startsWith("lot:") ? "A lot's picture" : "Your own picture"}</option>` : ""}</select>`);
    return `<div class="sc-sec">` + field("Setting", setting)
      + (lotErr ? `<p class="hint sc-err" role="alert">Couldn't list the lots: ${esc(lotErr)}. <button type="button" class="btn link small" id="scLotsAgain">Try again</button></p>` : "")
      + colour
      + (now === "room" ? `<div class="sc-tools"><button type="button" class="btn small" id="scRoom">Change the room…</button></div>` : "")
      + (!booth && S.extras && now === "picture" ? `<p class="hint">Nightlife adds the photo booth backdrop.</p>` : "")
      + `<input type="file" id="scPicFile" accept="image/png, image/jpeg, image/webp, image/gif, image/bmp" hidden>`
      + field("Light", `<select id="scLight">${LIGHTS.map(([k, t]) => `<option value="${k}"${k === (S.scene.light || "") ? " selected" : ""}>${t}</option>`).join("")}${S.scene.lighttrack ? `<option value="copied"${S.scene.light === "copied" ? " selected" : ""}>Copied from the video or photo</option>` : ""}</select>`)
      + field("Weather", `<select id="scWeather" title="Rain or snow falling, and snow lying on a lot">${WEATHER.map(([k, t]) => `<option value="${k}"${k === (S.scene.weather || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<label class="sc-check"><input type="checkbox" id="scShadows"${S.scene.noshadows ? "" : " checked"}> Shadows on the floor</label>`
      + `<div id="scGameLine">${gameLine()}</div>`
      + (S.scene.light && S.scene.light !== "game" ? `<p class="hint">Our own lighting, not the game's; it stays with the camera, as the game's portrait lights do.</p>` : "")
      + field("Frame", `<select id="scGuide">${GUIDES.map(([k, t]) => `<option value="${k}"${k === (S.scene.guide || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<label class="sc-check"><input type="checkbox" id="scGrid"${S.scene.grid ? " checked" : ""}> Rule-of-thirds grid</label>`
      + (S.scene.guide ? `<p class="hint">Save picture saves what's inside the frame.</p>` : "") + `</div>`
      + lotHtml()
      + fold("music", "Music", musicHtml(), !!S.scene.music)
      + fold("captions", "Captions and bubbles", captionsHtml(), false)
      + fold("fx", "Camera effects", effectsHtml(), false);
  }
  async function setSetting(v, sel) {
    const now = settingNow();
    const back = () => { if (sel) sel.value = now; };
    if (v === "+pic") { back(); return $("#scPicFile").click(); }
    if (v === "+lotpic") { back(); return lotDialog(); }
    if (v === "+room") { back(); return roomDialog(); }
    if (v === "+lots") { back(); return lotSceneDialog(); }
    if (v.startsWith("lot:")) {
      const id = +v.slice(4), l = (S.lotList?.lots || []).find(x => x.id === id);
      if (S.scene.lot?.id === id) return;
      return useLot({id, name: (l?.name || "").slice(0, 120), where: "front", turn: 0, things: true});
    }
    if (v === now || !v) return back();
    // a plain colour or a picture: the room or lot goes (one step of Undo)
    const last = store.get("f3dBackdrop", "dark");
    const want = v === "plain" ? (PLAIN.includes(last) ? last : "dark") : v === "picture" ? (F3D_BACKDROPS.some(b => b[0] === last) && !PLAIN.includes(last) ? last : "sky") : S.scene.backdrop;
    await change(["bg"], async () => { S.scene.backdrop = want; S.scene.room = null; S.scene.lot = null; S.err = ""; await loadRoom(); });
    render();
  }
  // a lot used for the scene (from Setting, the lot's controls or the box with where and turn); one that can't be
  // drawn isn't kept
  async function useLot(lot) {
    await change(["bg"], async () => {
      const was = S.scene.lot, wasRoom = S.scene.room;   // (what's kept for the same lot again is the caller's: the box with where and turn keeps the floor, walls and things taken off; a new Where starts on the ground)
      S.scene.lot = lot; S.err = "";
      if (lot) S.scene.room = null;   // (a lot or a room, not both)
      busy(lot ? "Reading the lot" : "");
      try { await loadRoom(true); } finally { busy(""); }
      if (lot && !S.room) { S.scene.lot = was; S.scene.room = wasRoom; await loadRoom(); }
    });
    render(); fit();
  }
  // (Part 7) a selection's tabs, Scene first; the first of the rest opens when the selection changes, unless the tab
  // open fits the new selection too
  function chooseTab(have) {
    const keys = have.filter(([, , b]) => b).map(([k]) => k), sig = S.sel.join() + "|" + (S.lotSel ?? "");
    if (keys.length < 2) { S.tabSig = sig; return; }   // (only Scene: the tab chosen before is kept for the next selection)
    if (S.tabSig !== sig) { S.tabSig = sig; if (S.rtab === "scene" || !keys.includes(S.rtab)) S.rtab = keys[1] || "scene"; }
    else if (!keys.includes(S.rtab)) S.rtab = keys[1] || keys[0];
  }
  function right() {
    const el = $("#scRight"); if (!el) return;
    const si = selSims(), ii = selItems(), playing = !!S.playing, err = S.err || S.actors.map(a => a.err).find(Boolean) || S.items.map(it => it.err).find(Boolean);
    let head = "";
    const tabs = [["scene", "Scene", sceneTabHtml()]];
    if (si.length === 1 && !ii.length) {
      const i = si[0], a = act(i), r = simRec(i), dis = a.busy || playing || r.locked;
      const uses = usesOf(a), standUses = uses.filter(u => !u[2]);
      // (Studio's "Relaxing in bed" has the hands resting; the photo studio's own has them straight out)
      const own = (isKid(a) ? [] : a.stage?.object_poses || []).filter(p => !(p[0] === "o-relax" && r.stance !== "o-relax" && uses.some(u => u[0] === "u-relax")));
      const seats = S.items.flatMap((it, k) => [...own, ...uses].filter(p => p[2] && p[2] === it.use && !it.rec.hidden)
        .flatMap(([pk, pt]) => ALONG.has(pk)   // (lying along a sofa: once, from its middle seat; not on an armchair)
          ? (["sofa", "loveseat"].includes(it.key) && it.slots.length ? [[`${k}|${pk}|${Math.floor((it.slots.length - 1) / 2)}`, pt, k]] : [])
          : it.slots.map((_, sl) => [`${k}|${pk}|${sl}`, `${pt}${it.slots.length > 1 ? ` (${it.use === "bed" ? (sl ? "right side" : "left side") : "seat " + (sl + 1)})` : ""}`, k])));
      // (Part 7) a piece to add and put them on in one step, in the first way they can use it: a crib for a baby
      const firstUse = use => [...own, ...uses].find(p => p[2] === use && !ALONG.has(p[0]));
      const adds = a.stage && !isPet(a) ? ADD_SEATS.filter(([k, , use]) => (ageCode(a) === 5) === (k === "crib") && firstUse(use)).map(([k, t, use]) => [`+add|${k}|${firstUse(use)[0]}`, t]) : [];
      // (Part 7, round 2) a baby's crib in each of the game's styles, as the crib's Style list has them (three with
      // every pack); the sofa, bed and armchair have 22 to 48 styles each, so they're added plain, to change in Style
      const cribs = adds.length && ageCode(a) === 5 ? styleList("crib") : null;
      const addGroups = cribs?.length > 1 ? [["Add a crib and lay them in it", cribs.map(([m, t], n) => [`${adds[0][0]}|${n ? m : ""}`, t])]]
        : adds.length ? [["Add one and put them on it", adds]] : [];
      // (Part 7) the game's camera poses and the rest of the old Poses list, as body poses (each a held moment)
      const mv = isPet(a) || isKid(a) ? null : movesOf(a), camPoses = (Array.isArray(mv) ? mv : []).filter(x => x[1] === "poses");
      const camGroups = [...new Set(camPoses.map(x => x[2]))], camNow = camPoseNow(a);
      // (0.23) the Pose tab: body pose and hands, the chosen joint, Turn; the rest folded underneath
      const tPose = a.stage ? (r.locked ? `<p class="hint">Locked: unlock them in In the scene to move or pose them.</p>` : "")
          // (round 2: Body pose and Hands one above the other, as side by side the column clipped their choices)
          + `<div class="sc-two one">` + (a.stage.stances?.length > 1 ? field("Body pose", `<select id="scStance"${dis ? " disabled" : ""}>`
            + (camNow ? "" : /^c-/.test(r.stance) ? `<option value="" selected>Couple pose</option>` : r.seat ? `<option value="" selected>On furniture</option>` : "")
            + a.stage.stances.map(k => `<option value="${esc(k)}"${!camNow && !/^c-/.test(r.stance) && !r.seat && k === (r.stance || "stand") ? " selected" : ""}>${esc((ageCode(a) === 5 && BABY_POSES[k]) || F3D_STANCES[k] || k)}</option>`).join("")
            + standUses.map(([k, t]) => `<option value="${esc(k)}"${!camNow && !r.seat && k === r.stance ? " selected" : ""}>${esc(t)}</option>`).join("")
            + camGroups.map(g => `<optgroup label="${esc(g)}">${camPoses.filter(x => x[2] === g).map(x => `<option value="move:${esc(x[0])}"${x[0] === camNow ? " selected" : ""}>${esc(x[3])}</option>`).join("")}</optgroup>`).join("") + `</select>`) : "")
          + (isPet(a) ? "" : field("Hands", `<select id="scHands"${dis ? " disabled" : ""}>${F3D_HANDS.map(([k, t]) => `<option value="${k}"${k === (r.hands || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`)) + `</div>`
          + (isPet(a) ? "" : holdHtml(a, r, dis))
          + (seats.length || addGroups.length ? field("On furniture", `<select id="scSeat"${dis ? " disabled" : ""}><option value="">Not on furniture</option>`
            + [...new Set(seats.map(x => x[2]))].map(k => `<optgroup label="${esc(S.items[k].label)}${S.items.filter(x => x.label === S.items[k].label).length > 1 ? " " + (S.items.filter((x, n) => n <= k && x.label === S.items[k].label).length) : ""}">`
              + seats.filter(x => x[2] === k).map(([v, t]) => `<option value="${v}"${r.seat && v === `${r.seat.item}|${r.stance}|${r.seat.slot}` ? " selected" : ""}>${esc(t)}</option>`).join("") + `</optgroup>`).join("")
            + addGroups.map(([g, list]) => `<optgroup label="${esc(g)}">${list.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("")}</optgroup>`).join("") + `</select>`)
            + (!seats.length && ageCode(a) === 5 ? `<p class="hint">No crib in the scene yet: choose ${cribs?.length > 1 ? "a crib style" : "A crib"} to add one and lay them in it.</p>` : "") : "")
          + (S.tool === "look" ? `<p class="hint">Choose Select or Pose to drag the round handles.</p>` : "")
          + jointHtml(a, dis)
          + turnSlider("scTurn", r.place.turn, `Turn ${r.name}`, dis)
          + (balanceHint(a) ? `<p class="hint">${balanceHint(a)}</p>` : "")
          + quickHtml(a, dis)
          + (isPet(a) ? "" : fold("saved", "Saved poses", posesHtml(a, dis), false))
          + fold("posemore", "More", `<div class="sc-field"><span>Body handles</span><div class="sc-seg" role="group" aria-label="Body handles">${(isPet(a) ? [["main", "Head and paws"], ["joints", "Every joint"]] : POINTS).map(([k, t]) => `<button type="button" class="chip-btn${(S.scene.points || "main") === k ? " on" : ""}" data-sc-points="${k}" aria-pressed="${(S.scene.points || "main") === k}">${t}</button>`).join("")}</div></div>`
            + (isPet(a) ? "" : `<label class="sc-check"><input type="checkbox" id="scMirrorLive"${store.get("scMirrorLive", false) ? " checked" : ""}> Mirror as you pose</label>`
              + `<label class="sc-check"><input type="checkbox" id="scFree"${S.scene.free ? " checked" : ""}> Let joints bend further than a body can</label>`)
            + `<div class="sc-tools"><button type="button" class="btn small" id="scResetPose"${dis || !a.sk ? " disabled" : ""}>Reset pose</button>`
            + (isPet(a) ? "" : `<button type="button" class="btn small" id="scMirrorL" title="Pose the right arm, hand and leg as the left ones"${dis || !a.sk ? " disabled" : ""}>Copy left side to right</button>`
            + `<button type="button" class="btn small" id="scMirrorR" title="Pose the left arm, hand and leg as the right ones"${dis || !a.sk ? " disabled" : ""}>Copy right side to left</button>`) + `</div>`, false)
        : loading(a) ? `<p class="hint" role="status">Getting ${esc(whoIn(i))} ready…</p>` : "";
      const tMoves = (a.stage && !isPet(a) && !isKid(a) ? movesHtml(si) : "")
        + (a.stage ? fold("sound", "Sound", soundHtml(a, r, dis), !!r.sound) : "")
        + (a.stage && !isPet(a) ? fold("motion", "Copied from a video", motionHtml(a, r, dis), !!r.motion) : "");
      const tFace = ""
        + (isPet(a) ? (a.stage ? (petFaces(a).length ? field("Expression", `<select id="scExpr"${a.busy || playing ? " disabled" : ""}>`
            + [["", "Resting face"], ...petFaces(a)].map(([k, t]) => `<option value="${k}"${k === (r.expr || "") ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`) : "")
            + field("Look at", lookSel(r, dis)) : "") : "")
        + (!isPet(a) && a.stage && S.expressions && Object.keys(S.expressions).length ? field("Expression", `<select id="scExpr"${a.busy || playing ? " disabled" : ""}>`
            + F3D_EXPRESSIONS.filter(([k]) => !k || S.expressions[k]).map(([k, t]) => `<option value="${k}"${k === (r.expr || "") ? " selected" : ""}>${t}</option>`).join("") + `</select>`)
          + field("Look at", lookSel(r, dis))
          + `<details class="sc-more"><summary>Face sliders</summary>` + FACE_SLIDERS.map(([k, t, nm]) =>
            field(t, `<input type="range" min="-100" max="100" step="5" data-sc-face="${k}" value="${Math.round(100 * ((r.face || {})[nm[0]] || 0))}"${dis ? " disabled" : ""}>`)).join("")
          + `<div class="sc-tools"><button type="button" class="btn small" id="scFaceReset"${Object.keys(r.face || {}).length ? "" : " disabled"}>Back to the expression</button></div></details>` : "");
      const tLooks = ""
        + (isKid(a) && a.stage ? field("Life stage", `<select id="scKidAge"${dis ? " disabled" : ""}>`
            + (a.family?.ages || []).map((t, n) => `<option value="${r.kid.k[0]}${n}"${r.kid.k === r.kid.k[0] + n ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)
          + `<div class="sc-tools"><button type="button" class="btn small" id="scKidRoll" title="Another possible child of the same parents"${dis ? " disabled" : ""}>Another child</button>`
          + `<button type="button" class="btn small" id="scKidMore" title="Keep this child and add another beside them"${dis ? " disabled" : ""}>Keep, and add another</button>`
          + `<button type="button" class="btn small" id="scAges" title="This child at every age, side by side"${dis ? " disabled" : ""}>Through the ages</button></div>`
          + `<p class="hint">One of their possible children, as Babies rolled them; the game rolls its own at the birth.</p>` : "")
        + (a.sim?.photo ? fold("photo", "Photo Sim", `<div class="sc-tools"><button type="button" class="btn small" id="scPhEdit"${dis ? " disabled" : ""}>Change their face and colours…</button></div>`
            + `<p class="hint">Made from a photo; in the game only once you put them there.</p>`, true) : "")
        + (a.stage && !isPet(a) && !isKid(a) ? (a.sim?.dead ? field("Drawn as", `<select id="scGhost"${dis ? " disabled" : ""}><option value="">As they were in life</option>`
            + GHOSTS.map(([k, t]) => `<option value="${k}"${k === r.ghost ? " selected" : ""}>A ghost: ${esc(t)}</option>`).join("") + `</select>`)
            + `<p class="hint">The colour is for how they died, which the tracker can't read from your saves yet.</p>` : "")
          + field("Life stage", `<select id="scAge"${dis ? " disabled" : ""}><option value="">Their own age (${esc(a.sim?.age || "")})</option>`
            + AGES.filter(k => k !== (a.sim?.age === "Young Adult" ? "Adult" : a.sim?.age)).map(k => `<option value="${k}"${k === r.age ? " selected" : ""}>${k}</option>`).join("") + `</select>`)
          + field("Outfit", `<select id="scOutfit"${dis ? " disabled" : ""}>${F3D_OUTFITS.map(([k, t]) => `<option value="${k}"${k === (r.outfit || "everyday") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
          + `<div class="sc-tools"><button type="button" class="btn small" id="scWard" title="Any installed outfit or hairstyle, custom content too"${dis ? " disabled" : ""}>Try on…</button>`
          + `<button type="button" class="btn small" id="scDress" title="Another outfit of the same kind"${dis ? " disabled" : ""}>Other outfits</button>`
          + (r.oseed || r.wear?.outfit ? `<button type="button" class="btn small" id="scOwnOutfit"${dis ? " disabled" : ""}>Their own</button>` : "") + `</div>`
          + (r.wear && /^c-/.test(r.stance || "") ? `<p class="hint">In a couple pose they wear their own clothes and hair.</p>` : "")
          + `<div class="sc-tools"><button type="button" class="btn small" id="scAges" title="${esc(a.sim?.first || "")} at every life stage, side by side"${dis ? " disabled" : ""}>Through the ages</button></div>`
          + hintMore("A new life stage or outfit starts the body pose again.", "At another age they wear their own clothes for it if the game kept some, else the game's.") : "");
      head = esc(r.name || "A Sim") + (r.locked ? ` <small>locked</small>` : "");
      tabs.push(["pose", "Pose", tPose], ["face", isPet(a) ? "Head" : "Face", tFace], ["looks", "Looks", tLooks], ["moves", "Moves", tMoves]);
    } else if (si.length > 1 && !ii.length) {
      const A = act(si[0]), B = act(si[1]);
      let tTog = "";
      const wait = si.filter(i => loading(act(i)));
      if (wait.length) {   // (Part 7, round 2: selected as they arrive; their choices once they're in)
        tTog = `<p class="hint" role="status">Getting ${esc(andList(wait.map(whoIn)))} ready…</p>`;
        head = esc(andList(si.map(whoIn)));
      } else if (si.length === 2) {
        const [i, j] = si, pairs = pairsFor(A, B), couples = couplesFor(A, B), busyAny = A.busy || B.busy || simRec(i).locked || simRec(j).locked;
        tTog = (couples.length ? field("Couple pose", `<select id="scCouple"${busyAny || playing ? " disabled" : ""}><option value="">None</option>`
            + couples.map(([k, t]) => `<option value="${k}"${k === S.scene.couple && simRec(i).stance === `c-${k}-a` ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`) : "")
          + (pairs.length ? field("Interaction", `<select id="scPair"${busyAny ? " disabled" : ""}><option value="">Choose one</option>`
            + pairs.map(([k, t]) => `<option value="${k}"${k === S.scene.pair ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)
            + `<div class="sc-tools"><button type="button" class="btn small primary" id="scPlay"${S.scene.pair && !busyAny ? "" : " disabled"}>${playing ? "Play again" : "Play"}</button>`
            + `<button type="button" class="btn small" id="scStop"${playing ? "" : " disabled"}>Stop</button>`
            + (pairs[0][4]?.pet || (pairs[0][4]?.kid && ageCode(A) !== ageCode(B) && !(grown(ageCode(A)) && grown(ageCode(B)))) ? "" : `<button type="button" class="btn small" id="scSwap" title="${esc(who(j))} leads instead"${busyAny ? " disabled" : ""}>Swap roles</button>`) + `</div>`
            + (pairs[0][4]?.swap ? `<p class="hint">${esc(who(j))} leads, ${esc(who(i))} answers.</p>` : `<p class="hint">${esc(who(i))} leads, ${esc(who(j))} answers.</p>`)
          : `<p class="hint">${isPet(A) && isPet(B) ? "Interactions between two pets aren't in Studio yet." : S.kidPairsErr && S.kidPairs === false ? esc(S.kidPairsErr) : "No interactions for these two yet."}</p>`)
          // (0.22) their possible child, whichever neighbourhoods they're from (the same roll Babies makes)
          + (kidsAble(A) && kidsAble(B) ? `<div class="sc-tools"><button type="button" class="btn small" id="scTheirKids" title="One of their possible children, added beside them"${playing ? " disabled" : ""}>Add their possible child</button></div>`
            + (hoodOf(A.rec) !== hoodOf(B.rec) ? `<p class="hint">From two neighbourhoods: ${esc(hoodLabel(hoodOf(A.rec)))} and ${esc(hoodLabel(hoodOf(B.rec)))}.</p>` : "") : "")
          + groupHtml(si, false) + copyHtml(si);
        head = `${esc(who(i))} and ${esc(who(j))}`;
      } else {
        tTog = groupHtml(si, true) + copyHtml(si);
        head = esc(andList(si.map(who)));
      }
      const able = si.filter(i => act(i)?.stage && !isPet(act(i)));
      const tPose = `<p class="hint">Choose one to pose them; the others stay as they are.</p><div class="sc-tools">`
        + si.map(i => `<button type="button" class="btn small" data-sc-pick="s${i}" title="Select ${esc(who(i))} on their own">Pose ${esc(who(i))}</button>`).join("") + `</div>`;
      const tFace = (able.length && S.expressions && Object.keys(S.expressions).length ? field("Expression for everyone", `<select id="scExprAll"${playing ? " disabled" : ""}><option value="" selected>Choose one…</option>`
          + F3D_EXPRESSIONS.filter(([k]) => k && S.expressions[k]).map(([k, t]) => `<option value="${k}">${t}</option>`).join("") + `<option value="-">Their resting faces</option></select>`) : "")
        + `<div class="sc-tools"><button type="button" class="btn small" id="scAllLookFace" data-sc-do="scAllLook"${playing ? " disabled" : ""}>Everyone looks at the camera</button></div>`
        + `<p class="hint">Or one at a time:</p><div class="sc-tools">` + si.map(i => `<button type="button" class="btn small" data-sc-pick="s${i}" title="Select ${esc(who(i))} on their own">${esc(who(i))}</button>`).join("") + `</div>`;
      const anyMoves = si.some(i => { const a = act(i); return a?.stage && !isPet(a) && !isKid(a); });
      tabs.push(["together", "Together", tTog], ["pose", "Pose", tPose], ["face", "Face", tFace], ["moves", "Moves", anyMoves ? movesHtml(si) : ""]);
    } else if (ii.length === 1 && !si.length) {
      const k = ii[0], r = S.scene.items[k];
      const styles = styleList(r.key);
      head = esc(r.label || r.key);
      tabs.push(["piece", "Furniture", (styles?.length > 1 && !/^cc[0-9a-f]{16}$/.test(r.model || "") && !LOT_MODEL.test(r.model || "") ? field("Style", `<select id="scModel"${r.locked || playing ? " disabled" : ""}>`
          + styles.map(([m, t], n) => `<option value="${n ? esc(m) : ""}"${(n ? m : "") === (r.model || "") ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`) : "")
        + turnSlider("scItemTurn", r.place.turn, `Turn the ${(r.label || "piece").toLowerCase()}`, r.locked || playing)
        // (0.35) who's on it: each a button that selects them
        + (() => { const on = S.scene.sims.map((x, i) => [x, i]).filter(([x]) => x.seat?.item === k);
            return on.length ? `<div class="sc-field"><span>Who's on it</span><div class="sc-tools">${on.map(([x, i]) => `<button type="button" class="btn small" data-sc-pick="s${i}" title="Select ${esc(who(i))}">${esc(x.name || who(i))}</button>`).join("")}</div></div>`
              : `<p class="hint">No one's on it: choose it under On furniture in a Sim's Pose tab.</p>`; })()
        + (r.locked ? `<p class="hint">Locked: unlock it in In the scene to move it.</p>` : `<p class="hint">With Select, drag it round the floor; anyone on it goes with it.</p>`)]);
    } else if (si.length || ii.length) {
      head = `${si.length + ii.length} selected`;
      tabs.push(["sel", "Selected", `<p class="hint">With Select, drag in the picture to move them all together.</p>` + (si.length > 1 ? groupHtml(si, true) + copyHtml(si) : "")]);
    } else if (lotThing(S.lotSel)) {   // (13e, 13f) a thing on the lot, clicked
      const t = lotThing(S.lotSel), use = ["sofa", "loveseat", "armchair", "diningchair", "doublebed", "singlebed"].includes(t[2]);
      head = esc(t[3]);
      tabs.push(["lotthing", "On the lot", `<div class="sc-tools">`
          + `<button type="button" class="btn small primary" id="scLotTake" title="Move, turn or remove it like the scene's furniture"${playing ? " disabled" : ""}>Make it a scene piece</button>`
          + `<button type="button" class="btn small" id="scLotDrop" title="Take it off the lot in this scene"${playing ? " disabled" : ""}>Take it away</button></div>`
          + `<p class="hint">${use ? "As a scene piece, Sims can sit or lie on it from their Pose tab." : "As a scene piece, it can be moved and turned."} The lot file isn't changed.</p>`]);
    } else head = esc(sceneTitle()) + (S.dirty && S.id ? ` <small>changed</small>` : "");
    chooseTab(tabs);
    let html = tabsHtml(tabs, `<h3 class="sc-sel" id="scSelName">${head}</h3>`);
    if (si.length || ii.length) html += `<div class="sc-tools sc-end"><button type="button" class="btn small" id="scRemove" title="Take ${si.length + ii.length > 1 ? "them" : "it"} out of the scene (Delete)"${playing ? " disabled" : ""}>Remove from scene</button></div>`;
    else if (!lotThing(S.lotSel)) html += `<p class="hint sc-end">Select a Sim or a piece of furniture to change it.</p>`;
    if (err) html += `<p class="hint sc-err" role="alert">${esc(err)} <button type="button" class="btn link small" id="scErrX">Close</button></p>`;
    const ae = document.activeElement, fid = el.contains(ae) ? ae.id : "";   // (the box being typed in or slid keeps the focus, and where the typing was)
    const sel = fid && typeof ae.selectionStart === "number" ? [ae.selectionStart, ae.selectionEnd] : null;
    el.innerHTML = html;
    const back = fid && el.querySelector("#" + CSS.escape(fid));
    if (back) { back.focus({preventScroll: true}); if (sel && typeof back.selectionStart === "number") try { back.setSelectionRange(...sel); } catch {} }
  }
  function hint() {
    const h = $("#scHint"); if (!h) return;
    const m = S.playing?.move, all = m?.all || (m ? [m.i] : []), label = m && (movesOf(act(m.i)) || []).find?.(x => x[0] === m.key)?.[3];
    h.textContent = MV.bgProg ? MV.bgProg + "." : MV.bgDone ? `The people in ${MV.bgDone.name || "the video"} are found: choose Copy from a video to see them.`
      : label ? `Playing ${label} on ${all.length === 2 ? "both" : all.length > 2 ? `all ${all.length}` : who(all[0])}. Press Space to stop.`
      : S.playing ? "Playing. Stop it (or press Space) to pose them again."
      : S.tool === "pose" ? (selSims().length === 1 ? "Click a part of the body to turn it, or drag a round handle. Drag elsewhere to look round." : "Select one Sim to pose them.")
      : S.tool === "look" ? "Drag to look round. Right-drag or Shift+drag slides the view; scroll zooms."
      : selSims().length === 1 ? "Drag a Sim to move them, or a round handle to pose them. Right-drag slides the view."
      : "Click to select, Shift+click for several, and drag to move them round the floor. Right-drag slides the view.";
  }

  // ---------------------------------------------------------------- what the controls do
  function wireCanvas(cv) {
    let drag = null, how = "", moved = false, downAt = null;
    const touches = new Map();
    let was2 = null;
    const pinch = () => { const [a, b] = [...touches.values()]; return {mid: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1}; };
    cv.style.touchAction = "none";
    cv.oncontextmenu = e => e.preventDefault();
    cv.onpointerdown = e => {
      try { cv.setPointerCapture(e.pointerId); } catch {}
      cv.focus({preventScroll: true});
      if (e.pointerType === "touch") {
        touches.set(e.pointerId, [e.clientX, e.clientY]);
        if (touches.size === 2) { drag = null; was2 = pinch(); return; }
        if (touches.size > 2) return;
      }
      drag = [e.clientX, e.clientY]; downAt = [e.offsetX, e.offsetY]; moved = false;
      how = e.button === 1 || e.button === 2 || e.shiftKey && S.tool !== "move" ? "pan" : S.tool === "look" || S.tool === "pose" ? "look" : "pick";
      if (how === "pick" && S.view) {   // Select and move: what's under the pointer is picked; dragging moves the selection
        const i = simAt(e.offsetX, e.offsetY), k = i < 0 ? itemAt(e.offsetX, e.offsetY) : -1, ref = i >= 0 ? "s" + i : k >= 0 ? "i" + k : "";
        if (e.shiftKey) { if (ref) S.sel = S.sel.includes(ref) ? S.sel.filter(r => r !== ref) : [...S.sel, ref]; how = "none"; sideAndTop(); return; }
        if (ref && !S.sel.includes(ref)) { S.sel = [ref]; S.lotSel = null; sideAndTop(); }
        if (!ref) { how = "look"; return; }   // empty floor: look round (a click without moving clears the selection)
        const parts = [...new Set([...selSims().map(x => "s" + x), ...(selItems().length ? ["items"] : []), ...(selItems().length ? S.scene.sims.map((r, x) => r.seat ? "s" + x : null).filter(Boolean) : [])])];
        how = dragStart(parts) ? "move" : "none";
      }
    };
    cv.onpointermove = e => {
      if (!S.view) return;
      if (touches.has(e.pointerId)) {
        touches.set(e.pointerId, [e.clientX, e.clientY]);
        if (touches.size === 2 && was2) {
          const now = pinch(), r = cv.getBoundingClientRect();
          panBy(now.mid[0] - was2.mid[0], now.mid[1] - was2.mid[1]); zoomBy(now.d / was2.d, now.mid[0] - r.left, now.mid[1] - r.top);
          was2 = now; redraw(); return;
        }
      }
      if (!drag) return;
      const dx = e.clientX - drag[0], dy = e.clientY - drag[1]; drag = [e.clientX, e.clientY];
      if (Math.abs(dx) + Math.abs(dy) > 0) moved = true;
      if (how === "pan") panBy(dx, dy);
      else if (how === "look") viewTo(cam().yaw + dx * 0.008, cam().pitch + dy * 0.3);
      else if (how === "move") moveSel(dx, dy, cv);
      else return;
      redraw();
    };
    cv.onpointerup = cv.onpointercancel = e => {
      touches.delete(e.pointerId);
      if (touches.size < 2) was2 = null;
      if (how === "move") dragEnd();
      else if (how === "look" && !moved && S.tool === "move" && (S.sel.length || S.lotSel != null || S.room?.stage?.things)) {   // (13e: or a thing on the lot)
        const n = downAt ? lotThingAt(downAt[0], downAt[1]) : null;
        if (n != null || S.sel.length || S.lotSel != null) { S.sel = []; S.lotSel = n; sideAndTop(); lotMark(); }
      }
      else if (how === "look" && !moved && S.tool === "pose" && downAt && S.view) {   // Pose: a click on a Sim selects them; on the one selected, chooses the joint there
        const cur = selSims().length === 1 ? selSims()[0] : -1, here = cur >= 0 ? jointAt(act(cur), downAt[0], downAt[1]) : null;
        if (here) { S.joint = here; S.rtab = "pose"; sideAndTop(); requestAnimationFrame(() => $("#scGizmo")?.focus({preventScroll: true})); }
        else {
          const i = simAt(downAt[0], downAt[1]);
          if (i >= 0 && i !== cur) { S.sel = ["s" + i]; S.joint = jointAt(act(i), downAt[0], downAt[1]) || S.joint; if (S.joint) S.rtab = "pose"; sideAndTop(); }
          else if (i < 0 && S.joint) { S.joint = ""; sideAndTop(); }   // (a click on nothing lets the joint go)
        }
      }
      drag = null; how = "";
    };
    cv.onwheel = e => { e.preventDefault(); zoomBy(e.deltaY < 0 ? 1.1 : 1 / 1.1, e.offsetX, e.offsetY); redraw(); };
    cv.ondblclick = e => {
      if (!S.view) return;
      const i = simAt(e.offsetX, e.offsetY), a = i >= 0 && act(i), hip = a && worldOf(a, a.sk.at.pelvis !== undefined ? "pelvis" : "root_trans");
      if (hip) { lookAt(hip); redraw(); return; }
      const k = itemAt(e.offsetX, e.offsetY);
      if (k >= 0) { lookAt(S.view.placed([0, 0, 0.4], S.items[k].slot)); redraw(); return; }
      const w = lotInfo() && !S.playing && lotFloorAt(e.offsetX, e.offsetY);   // (13d: the scene moved to that spot on the lot)
      if (w) moveSpot(w.at, w.level);
    };
  }
  // the selection moved round the floor by a drag across the picture (locked ones stay)
  function moveSel(dx, dy, cv) {
    const c = S.view.camera, cy = Math.cos(c.yaw), sy = Math.sin(c.yaw);
    const anchor = (() => {
      const i = selSims().find(x => act(x).sk && act(x).slot !== undefined);
      if (i !== undefined) { const a = act(i), b = a.sk.at.pelvis ?? a.sk.at.root_trans; return projectOf(a, M.world(a.sk)[b].t); }
      const k = selItems().find(x => S.items[x].slot !== undefined);
      return k !== undefined ? S.view.project([0, 0, 0.4], S.items[k].slot) : null;
    })();
    if (!anchor) return;
    const side = -2 * dx / cv.clientWidth * anchor.depth / c.s, away = 2 * -dy / cv.clientHeight * anchor.depth / c.s;
    const mx = side * cy + away * sy, my = -side * sy + away * cy;
    for (const i of selSims()) { const r = simRec(i); if (r.locked) continue; r.place.x += mx; r.place.y += my; r.seat = null; }
    for (const k of selItems()) {
      const r = S.scene.items[k]; if (r.locked) continue;
      r.place.x += mx; r.place.y += my;
      S.scene.sims.forEach((s, i) => { if (s.seat?.item === k) seatPlace(i); });
    }
  }
  const redraw = () => { if (!S.playing) draw(); else place(); };

  function wire() {
    const el = $("#studioScene");
    el.addEventListener("keydown", keys);
    // (0.25) kind to the PC: a playing animation or interaction stops while the page is hidden. A recording is left
    // alone (stopping it would lose it), though the browser pauses drawing while hidden, so it's best kept in view.
    if (!S.hideWired) {
      S.hideWired = true;
      document.addEventListener("visibilitychange", () => { if (document.hidden && S.open && S.playing && !S.playing.record && !S.playing.rec) { stopPlay(); sideAndTop(); } });
    }
    el.addEventListener("click", async e => {
      const t = e.target;
      // (0.23) menus: the button opens and closes one; a choice, or a click anywhere else, closes it
      const mb = t.closest("[data-sc-menu]");
      if (mb) { S.menu = S.menu === mb.dataset.scMenu ? "" : mb.dataset.scMenu; sideAndTop(); const m = S.menu; if (m) requestAnimationFrame(() => S.menu === m && $(`#${m}`)?.nextElementSibling?.querySelector("button:not([disabled]), select, input")?.focus({preventScroll: true})); return; }
      // (Part 7) in the In the scene list, Shift+click, Hide and Lock leave it open; picking one closes it
      const keepList = S.menu === "scListMenu" && t.closest("#scListMenuPop") && (t.closest("[data-sc-hide], [data-sc-lock]") || (e.shiftKey && t.closest("[data-sc-pick]")));
      if (S.menu && !keepList && !t.closest(".sc-menu-pop label, .sc-menu-pop select, .sc-menu-pop input")) {
        const m = S.menu, inPop = document.activeElement?.closest?.(".sc-menu-pop") || t.closest(".sc-menu-pop");
        closeMenus();
        if (inPop) $(`#${m}`)?.focus({preventScroll: true});   // (after a choice: back on its menu's button, which keeps it through a redraw)
      }
      const tab = t.closest("[data-sc-tab]");
      if (tab) { S.rtab = tab.dataset.scTab; store.set("scTab", S.rtab); return right(); }
      const tool = t.closest("[data-sc-tool]"); if (tool) { S.tool = tool.dataset.scTool; store.set("scTool", S.tool); if (S.tool === "pose") S.rtab = "pose"; return sideAndTop(); }
      const qu = t.closest("[data-sc-quality]");
      if (qu) { store.set("scQuality", qu.dataset.scQuality); Q.auto = "high"; Q.n = Q.slow = 0; S.menu = ""; render(); return; }   // (0.33)
      if (t.closest("[data-sc-follow]")) {   // (13d)
        S.menu = "";
        if (S.follow) S.follow = null;
        else if (selSims().length === 1) S.follow = simRec(selSims()[0]);
        else { sideAndTop(); return toast("Select one Sim first, then choose Follow."); }
        sideAndTop(); return redraw();
      }
      const v = t.closest("[data-sc-view]");
      if (v) { if (v.dataset.scView === "reset") resetView(); else viewOf(v.dataset.scView); return redraw(); }
      const pick = t.closest("[data-sc-pick]");
      if (pick) {
        const ref = pick.dataset.scPick, fromList = !!pick.closest("#scListMenuPop");
        S.sel = e.shiftKey ? (S.sel.includes(ref) ? S.sel.filter(r => r !== ref) : [...S.sel, ref]) : [ref];
        sideAndTop();
        if (fromList && S.menu) requestAnimationFrame(() => $(`#scListMenuPop [data-sc-pick="${ref}"]`)?.focus({preventScroll: true}));   // (Shift+click: the list stays, and so does the focus)
        return;
      }
      const hide = t.closest("[data-sc-hide]");
      if (hide) {
        const ref = hide.dataset.scHide;
        await change([ref[0] === "s" ? ref : "items"], () => { const r = ref[0] === "s" ? simRec(+ref.slice(1)) : S.scene.items[+ref.slice(1)]; r.hidden = !r.hidden; });
        render();
        return $("#scHide-" + ref)?.focus({preventScroll: true});
      }
      const lock = t.closest("[data-sc-lock]");
      if (lock) {
        const ref = lock.dataset.scLock;
        await change([ref[0] === "s" ? ref : "items"], () => { const r = ref[0] === "s" ? simRec(+ref.slice(1)) : S.scene.items[+ref.slice(1)]; r.locked = !r.locked; });
        sideAndTop();
        return $("#scLock-" + ref)?.focus({preventScroll: true});
      }
      const add = t.closest("[data-sc-add]"); if (add) return addDialog(add.dataset.scAdd);
      if (t.closest("[data-sc-open-dlg]")) return openDialog();
      const ca = t.closest("[data-sc-capadd]"); if (ca) return addCaption(ca.dataset.scCapadd);
      const cd = t.closest("[data-sc-capdel]");
      if (cd) { await change(["bg"], () => { S.scene.captions = capsOf().filter(c => c.id !== cd.dataset.scCapdel); }); sideAndTop(); return draw(); }
      const qp = t.closest("[data-sc-quick]"); if (qp) { const [k, h] = qp.dataset.scQuick.split("|"); return quickPose(k, h); }
      const mt = t.closest("[data-sc-movetab]"); if (mt) { S.moveTab = mt.dataset.scMovetab; return right(); }
      const lay = t.closest("[data-sc-layout]"); if (lay) return arrange(lay.dataset.scLayout);
      const grp = t.closest("[data-sc-group]"), gp = grp && GROUP_POSES.find(g => g[0] === grp.dataset.scGroup);
      if (gp) return arrange(gp[2], gp[3]);
      const pts = t.closest("[data-sc-points]");
      if (pts) { S.scene.points = pts.dataset.scPoints; return sideAndTop(); }
      const b0 = t.closest("button"), id = b0?.dataset.scDo || b0?.id;   // (data-sc-do: More's copies of the wide window's buttons)
      const acts = {
        scUndo: () => step(true), scRedo: () => step(false), scPhoto: pictureDialog, scSave: saveDialog, scSaveNew: () => saveDialog(true), scOpen: openDialog, scCopy: copyDialog, scGameSong: songDialog, scRecolour: () => maker(), scMts: mtsDialog, scMade: madeDialog, scKeys: keysCard, scClose: close,
        scPicAgain: () => $("#scPicFile").click(), scLotPicAgain: () => lotDialog(),
        scRemove: removeSel, scErrX: () => { S.err = ""; S.actors.forEach(a => { if (a.sim || a.rec.kid) a.err = ""; }); S.items.forEach(it => { it.err = ""; }); sideAndTop(); retryPictures(); refresh(); draw(); },
        scPlay: () => S.scene.pair && playPair(S.scene.pair), scStop: () => { stopPlay(true); sideAndTop(); },
        scSwap: () => {
          const was = !!S.playing; stopPlay();
          const [i, j] = selSims(); S.sel = ["s" + j, "s" + i];
          if (!pairsFor(act(j), act(i)).some(p => p[0] === S.scene.pair)) S.scene.pair = "";
          if (was && S.scene.pair) playPair(S.scene.pair); else sideAndTop();
        },
        scTheirKids: () => theirChild(), scMirrorL: () => mirrorPose("l"), scMirrorR: () => mirrorPose("r"), scJointReset: () => resetJoint(), scJointMirror: () => mirrorJoint(),
        scRings: () => { store.set("scRings", ringsOwn() ? "screen" : "own"); sideAndTop(); }, scAges: () => throughAges(selSims()[0]),
        scAllLook: async () => { const si = selSims(); await change(si.map(i => "s" + i), () => si.forEach(i => { simRec(i).look = "camera"; })); si.forEach(i => posed(act(i))); draw(); },
        scDress: async () => { const i = selSims()[0]; await change(["s" + i], async () => { const r = simRec(i); r.oseed = 1 + Math.floor(Math.random() * 1e9); if (r.wear) r.wear = r.wear.hair ? {hair: r.wear.hair, hname: r.wear.hname} : null; act(i).pending = null; await refresh(); }); sideAndTop(); },
        scOwnOutfit: async () => { const i = selSims()[0]; await change(["s" + i], async () => { const r = simRec(i); r.oseed = 0; if (r.wear) r.wear = r.wear.hair ? {hair: r.wear.hair, hname: r.wear.hname} : null; act(i).pending = null; await refresh(); }); sideAndTop(); },
        scRoom: () => roomDialog(),
        scLotsAgain: () => { lotList(true); right(); },
        scLotTake: () => lotTake(S.lotSel), scLotDrop: () => lotDrop(S.lotSel), scLotBack: () => lotBack(), scLotHome: () => lotHome(),
        scTCam: setCamKey, scTCamDrop: dropCamKey,
        scTCamTrackOff: async () => { await change(["bg"], () => { S.scene.camtrack = null; }); timeBar(); draw(); },
        scMoveHold: holdMove, scMoveStop: () => { if (S.playing?.gd) return gameDanceStop(); stopPlay(true); sideAndTop(); }, scMoveKeys: moveToKeys,
        scGdGo: () => gameDance(), scGdStop: () => gameDanceStop(), scBringPlayed: () => bringPlayed(),
        scAnim: () => {
          S.anim = !S.anim;
          if (!S.anim && S.playing?.timeline) stopPlay();
          for (const a of S.actors) if (a.rec.motion) { a.shown = null; if (S.anim) showAt(a, S.time, false); else posed(a); }
          sideAndTop(); onResize(); draw();
        },
        scTPlay: () => (S.playing?.timeline ? stopPlay() : playTimeline()),
        scTKey: setKey, scTDrop: dropKey,
        scSndPick: () => soundDialog(selSims()[0]),
        scMusPick: () => soundDialog("music"),
        scMusOff: () => { hush(); setSound("music", null); },
        scMusHear: () => { const m = S.scene.music; if (m) hear(m.src, t.closest("button")); },
        scMvOpen: () => motionDialog(selSims()[0]),
        scWard: () => wardrobeDialog(selSims()[0]),
        scPhEdit: async () => { const r = simRec(selSims()[0]), ps = (await photoSims()).find(x => x.id === r?.photo); if (ps) photoDialog(ps); else toast("Couldn't open that photo Sim: it isn't there any more. Try again.", true); },
        scMvFix: () => fixDialog(selSims()[0]),
        scMvOff: async () => { const i = selSims()[0]; MOTION_REPORTS.delete(simRec(i)?.guid || ""); await change(["s" + i], () => { simRec(i).motion = null; delete simRec(i).more; }); const a = act(i); if (a) { a.shown = null; posed(a); } draw(); sideAndTop(); },
        scSndOff: () => { hush(); setSound(selSims()[0], null); },
        scSndHear: () => { const s = simRec(selSims()[0])?.sound; if (s) hear(s.src, t.closest("button")); },
        scTRec: () => playTimeline(true),
        scKidRoll: async () => {   // another roll of the same parents, in the same place; everyone else keeps their pose
          const i = selSims()[0], r = simRec(i);
          if (!r?.kid) return;
          await change(S.scene.sims.map((_, j) => "s" + j), async () => {
            const kid = {...r.kid, seed: 1 + Math.floor(Math.random() * 1e9), oseed: 0, firstborn: ""}, g = kidGuid(kid);
            regard(r.guid, g); r.kid = kid; r.guid = g; r.stance = ""; r.pose = null; act(i).pending = null; await refresh();
          });
          sideAndTop();
        },
        scKidMore: async () => {   // (0.35) this roll stays in view; another of the same parents joins the scene
          const r = simRec(selSims()[0]);
          if (!r?.kid) return;
          const t = r.place.turn || 0, side = {x: r.place.x - Math.cos(t) * GAP, y: r.place.y - Math.sin(t) * GAP, turn: t};   // (as Through the ages places them)
          await addKids([{...r.kid, seed: 1 + Math.floor(Math.random() * 1e9), oseed: 0, firstborn: ""}], side);
          sideAndTop();
        },
        scFaceReset: async () => { const i = selSims()[0]; await change(["s" + i], () => { simRec(i).face = {}; }); express(act(i)); draw(); sideAndTop(); },
        scPoseSave: () => savePoseDialog(), scPoseList: () => posesDialog(),
        scCopyPose: async () => {
          const si = selSims(), src = act(si[0]);
          if (!src?.sk) return;
          await change(si.slice(1).map(i => "s" + i), () => {
            for (const i of si.slice(1)) {
              const a = act(i);
              if (!a?.sk || simRec(i).locked || isPet(a) !== isPet(src)) continue;   // (a Sim's bones and a pet's only share names)
              src.sk.names.forEach((n, k) => { const b = a.sk.at[n]; if (b !== undefined && !/^(auskel|root_trans|root_rot)$/.test(n) && src.sk.num[k] >= 0) a.sk.q[b] = src.sk.q[k].slice(); });
              limit(a);
            }
          });
          si.forEach(i => posed(act(i))); draw(); sideAndTop();
        },
        scResetPose: async () => {
          const i = selSims()[0], a = act(i);
          await change(["s" + i], () => { a.sk = M.skeleton(a.start); simRec(i).hands = ""; });
          posed(a); draw(); sideAndTop();
        },
      };
      if (acts[id]) acts[id]();
    });
    el.addEventListener("change", async e => {
      const t = e.target, si = selSims();
      if (t.id === "scModel") return setModel(selItems()[0], t.value);
      if (t.id === "scFxLook" || t.dataset.scFx) {
        await change(["bg"], () => { const f = {...fxOf()}; if (t.id === "scFxLook") f.look = t.value; else f[t.dataset.scFx] = t.checked; S.scene.fx = f; });
        return draw();
      }
      if (t.dataset.scCapwho) { const id = t.dataset.scCapwho; await change(["bg"], () => { S.scene.captions = capsOf().map(c => c.id === id ? {...c, who: t.value} : c); }); return draw(); }
      if (t.dataset.scCaptext) { const id = t.dataset.scCaptext; S.capDraft = null; await change(["bg"], () => { S.scene.captions = capsOf().map(c => c.id === id ? {...c, text: capText(t.value)} : c); }); return draw(); }
      if (t.id === "scMirrorLive") { store.set("scMirrorLive", t.checked); return; }
      if (t.id === "scGdFam") { store.set("scGdFam", t.value); return right(); }   // (1.05)
      if (t.id === "scGdSkill") { store.set(gdFam().skill === "own" ? "scGdOwn" : "scGdSkill", t.value === "save" ? "save" : +t.value); return; }
      if (t.id === "scMove" && t.value) return t.value.startsWith("ours:") ? chooseOurDance(si, t.value.slice(5)) : playMove(si, t.value);
      if (t.id === "scTLen" || t.id === "scTLoop" || t.id === "scTAlive") {
        await change(["bg"], () => {
          const T = tl();
          if (t.id === "scTLen") { T.len = +t.value; S.time = Math.min(S.time, T.len); }
          if (t.id === "scTLoop") T.loop = t.checked;
          if (t.id === "scTAlive") T.alive = t.checked;
        });
        return scrub(S.time);
      }
      if (t.id === "scSetting") return setSetting(t.value, t);
      if (t.id === "scLotAt" || t.id === "scLotSpin" || t.id === "scLotStuff") {   // (Part 7: the lot's place, turn and things, after choosing it)
        const l = {...S.scene.lot};
        if (t.id === "scLotAt") { l.where = t.value; delete l.at; delete l.level; }
        if (t.id === "scLotSpin") l.turn = +t.value;
        if (t.id === "scLotStuff") l.things = t.checked;
        return useLot(l);
      }
      if (t.id === "scExprAll" && t.value) {   // (Part 7: one expression for everyone selected, one step of Undo)
        const v = t.value === "-" ? "" : t.value, who2 = si.filter(i => act(i)?.stage && !isPet(act(i)));
        await change(who2.map(i => "s" + i), () => who2.forEach(i => { simRec(i).expr = v; }));
        who2.forEach(i => express(act(i))); draw(); return sideAndTop();
      }
      if (t.id === "scBg") {
        const v = t.value;
        await setBackdrop(v);
        if (F3D_BACKDROPS.some(b => b[0] === v)) store.set("f3dBackdrop", v);
        return;
      }
      if (t.id === "scPicFile") { const f = t.files?.[0]; t.value = ""; if (f) ownPicture(f); return; }
      if (t.id === "scGuide") { S.scene.guide = t.value; S.dirty = true; return frame(); }
      if (t.id === "scGrid") { S.scene.grid = t.checked; S.dirty = true; return frame(); }
      if (t.id === "scStance" && t.value.startsWith("move:")) return cameraPose(si[0], t.value.slice(5), t);
      if (t.id === "scStance") {
        const i = si[0];
        await change(["s" + i], async () => { const r = simRec(i); r.stance = t.value === "stand" ? "" : t.value; r.with = ""; r.seat = null; act(i).pending = null; await refresh(); });
        return sideAndTop();
      }
      if (t.id === "scSeat" && t.value.startsWith("+add|")) return addAndSit(si[0], ...t.value.split("|").slice(1));
      if (t.id === "scSeat") {
        const i = si[0];
        await change(["s" + i], async () => {
          const r = simRec(i);
          if (!t.value) { r.seat = null; r.stance = ""; r.place.y = 0; }
          else { const [k, pk, sl] = t.value.split("|"); r.seat = {item: +k, slot: +sl}; r.stance = pk; seatPlace(i); }
          r.with = ""; act(i).pending = null;
          await refresh();
        });
        return sideAndTop();
      }
      if (t.id === "scHands") { const i = si[0], a = act(i); await change(["s" + i], () => { simRec(i).hands = t.value; handShape(a, t.value); }); posed(a); return draw(); }
      if (t.id === "scFree") {   // (one step of Undo, with every pose it brings back within range)
        await change(["bg", ...S.scene.sims.map((_, i) => "s" + i)], () => { S.scene.free = t.checked; if (!t.checked) S.actors.forEach(limit); });
        S.actors.forEach(posed); draw(); return sideAndTop();
      }
      if (t.id === "scHold" || t.id === "scHoldHand") {
        const i = si[0], a = act(i), r0 = simRec(i), h = heldOf(r0);
        const item = t.id === "scHold" ? t.value : h?.item, hand = t.id === "scHoldHand" ? t.value : h?.hand || S.heldList?.find(x => x[0] === t.value)?.[2] || "r";
        await change(["s" + i], () => {
          const r = simRec(i); r.hold = item ? `${item}|${hand}` : "";
          if (h && (!item || h.hand !== hand)) handShape(a, r.hands || "", [h.hand]);   // (the hand let go of: as the Hands choice has it)
          if (item && (!h || h.hand !== hand)) handShape(a, "fist", [hand]);
        });
        posed(a); await refresh(); return sideAndTop();
      }
      if (t.id === "scLook") { const i = si[0]; await change(["s" + i], () => { simRec(i).look = t.value; }); posed(act(i)); return draw(); }
      if (t.id === "scKidAge") {   // (the same child at another age: their pose starts again)
        const i = si[0], r0 = simRec(i), want = kidGuid({...r0.kid, k: t.value});
        if (S.scene.sims.some((x, j) => j !== i && x.guid === want)) { t.value = r0.kid.k; return toast("They're in the scene at that age already."); }
        await change(S.scene.sims.map((_, j) => "s" + j), async () => { regard(r0.guid, want); const r = simRec(i); r.kid = {...r.kid, k: t.value}; r.guid = want; r.stance = ""; r.pose = null; act(i).pending = null; await refresh(); });
        return sideAndTop();
      }
      if (t.id === "scGhost") { const i = si[0]; await change(["s" + i], () => { simRec(i).ghost = t.value; }); draw(); return sideAndTop(); }
      if (t.id === "scShadows") { await change(["bg"], () => { S.scene.noshadows = !t.checked; }); return draw(); }
      if (t.id === "scLotWalls" || t.id === "scLotTop") {   // (13d: drawn differently, nothing fetched)
        const k = t.id === "scLotWalls" ? "walls" : "top", v = k === "top" ? +t.value : t.value;
        await change(["bg"], () => { const l = {...S.scene.lot}; if (v) l[k] = v; else delete l[k]; S.scene.lot = l; });
        if (k === "walls") sideAndTop();   // ("Show up to"'s first choice names what it is now)
        return draw();
      }
      if (t.id === "scLotLevel") {
        const L = +t.value;
        await lotMove({at: S.scene.lot.at || lotInfo()?.spot, level: L}, "Going to that floor", true);
        return sideAndTop();
      }
      if (t.id === "scWeather") { await change(["bg"], () => { S.scene.weather = t.value; }); draw(); return sideAndTop(); }   // (phase 3.3)
      if (t.id === "scLight") { await change(["bg"], async () => { S.scene.light = t.value; if (S.scene.lot) await loadRoom(); }); draw(); return sideAndTop(); }   // (1.05: a lot's lamps go on or off)
      if (t.id === "scAge") {
        const i = si[0];
        // (their partner in a couple pose stands normally again too: one step of Undo for both)
        const r0 = simRec(i), mate = r0.with ? S.scene.sims.findIndex((x, k) => k !== i && x.with === r0.guid) : -1;
        await change(["s" + i, ...(mate >= 0 ? ["s" + mate] : [])], async () => {
          const r = simRec(i); r.age = t.value; r.stance = ""; r.with = ""; r.seat = null; act(i).pending = null;
          if (mate >= 0) { const m = simRec(mate); m.stance = ""; m.with = ""; act(mate).pending = null; }
          await refresh();
        });
        return sideAndTop();
      }
      if (t.id === "scOutfit") {
        const i = si[0];
        await change(["s" + i], async () => { const r = simRec(i); r.outfit = t.value === "everyday" ? "" : t.value; r.oseed = 0; if (r.wear) r.wear = r.wear.hair ? {hair: r.wear.hair, hname: r.wear.hname} : null; act(i).pending = null; await refresh(); });
        return sideAndTop();
      }
      if (t.id === "scPoseUse" && t.value) {
        const p2 = (savedPoses || []).find(x => x.id === t.value);
        t.value = "";
        return p2 && usePose(si[0], p2);
      }
      if (t.id === "scMvAt") {
        const i = si[0], m = simRec(i)?.motion;
        if (!m) return;
        const span = Math.max(...copiedMoves(simRec(i)).map(moveEnd)) - m.at, dur = span, at = Math.max(0, Math.min(60 - span, Math.round((+t.value || 0) * 10) / 10));   // (0.34: all its movements within 60 s)
        await change(["s" + i, "bg"], () => {
          simRec(i).motion = {...m, at};
          if (simRec(i).more) simRec(i).more = simRec(i).more.map(x => ({...x, at: Math.round((x.at + at - m.at) * 100) / 100}));   // (0.34: the ones after it move with it)
          // (a camera copied with this movement keeps in step with it)
          const T = S.scene.camtrack;
          if (T && Math.abs(T.at - m.at) < 1e-6) S.scene.camtrack = {...T, at: Math.max(0, Math.min(60, at))};
          const LT = S.scene.lighttrack;   // (0.32: and the lighting copied with it)
          if (LT && Math.abs(LT.at - m.at) < 1e-6) S.scene.lighttrack = {...LT, at: Math.max(0, Math.min(60, at))};
          if (tl().len < at + dur) tl().len = LENGTHS.find(x => x >= at + dur) || 60;
        });
        sideAndTop();
        return scrub(S.time);
      }
      if (t.id === "scMusAt" || t.id === "scMusVol") {
        const m = S.scene.music;
        if (!m) return;
        return setSound("music", {...m, ...(t.id === "scMusAt" ? {at: Math.max(0, Math.min(60, Math.round((+t.value || 0) * 10) / 10))} : {vol: Math.max(0, Math.min(1, (+t.value || 0) / 100))})});
      }
      if (t.id === "scSndAt" || t.id === "scSndLips") {
        const i = si[0], s = simRec(i)?.sound;
        if (!s) return;
        return setSound(i, {...s, ...(t.id === "scSndAt" ? {at: Math.max(0, Math.min(60, Math.round((+t.value || 0) * 10) / 10))} : {lips: t.checked})});
      }
      if (t.id === "scExpr") { const i = si[0]; await change(["s" + i], () => { simRec(i).expr = t.value; }); express(act(i)); return draw(); }
      if (t.dataset.scJoint !== undefined || t.dataset.scFace !== undefined) { dragEnd(); return sideAndTop(); }
      if (t.id === "scPair") { if (t.value) playPair(t.value); else { stopPlay(); S.scene.pair = ""; sideAndTop(); } return; }
      if (t.id === "scCouple") return couplePose(t.value);
    });
    // turning with a slider: one step of Undo per turn (when it's let go)
    el.addEventListener("input", e => {
      const t = e.target;
      if (t.id === "scTimeAt") return scrub(+t.value);
      if (t.dataset.scCaptext) { S.capDraft = {id: t.dataset.scCaptext, text: capText(t.value)}; fxLive(); return; }   // (shown as it's typed; one step of Undo when it's left)
      if (t.id === "scMoveFind") {   // (the list follows the search as it's typed; the box keeps its place)
        S.moveFind = t.value; const at = t.selectionStart; right();
        const box = $("#scMoveFind"); if (box) { box.focus(); try { box.setSelectionRange(at, at); } catch {} }
        return;
      }
      if (t.dataset.scJoint !== undefined) {   // (a joint's slider or number box: one of its three values from the start, kept within its range)
        const i = selSims()[0], a = act(i), n = S.joint, b = a?.sk?.at[n];
        if (b === undefined || !a.start0 || t.value === "" || !isFinite(+t.value)) return;
        if (dragStep?.kind !== "joint:" + i && !dragStart(["s" + i], "joint:" + i)) return;
        const lo = +t.min, hi = +t.max, val = Math.max(lo, Math.min(hi, +t.value));
        setJointValue(a, +t.dataset.scJoint, val);
        afterJoint(a);
        document.querySelectorAll(`[data-sc-joint="${t.dataset.scJoint}"]`).forEach(o => { if (o !== t) o.value = String(Math.round(val)); });
        if (t.type === "number") { clearTimeout(keyStepT); keyStepT = setTimeout(dragEnd, 700); }
        return;
      }
      if (t.dataset.scFace !== undefined) {
        const i = selSims()[0], r = simRec(i), names = FACE_SLIDERS.find(f => f[0] === t.dataset.scFace)[2];
        if (dragStep?.kind !== "face:" + i && !dragStart(["s" + i], "face:" + i)) return;
        r.face = {...(r.face || {})};
        for (const nm of names) { if (+t.value) r.face[nm] = +t.value / 100; else delete r.face[nm]; }
        express(act(i)); draw();
        return;
      }
      if (t.id === "scTurn") {
        const i = selSims()[0];
        if (dragStep?.kind !== "turn:" + i && !dragStart(["s" + i], "turn:" + i)) return sideAndTop();
        simRec(i).place.turn = +t.value * deg; simRec(i).seat = null; draw();
      } else if (t.id === "scItemTurn") {
        const k = selItems()[0];
        if (dragStep?.kind !== "item:" + k && !dragStart(["items", ...S.scene.sims.map((r, x) => r.seat ? "s" + x : null).filter(Boolean)], "item:" + k)) return sideAndTop();
        S.scene.items[k].place.turn = +t.value * deg;
        S.scene.sims.forEach((s, x) => { if (s.seat?.item === k) seatPlace(x); });
        draw();
      }
    });
    el.addEventListener("pointerup", e => { if (dragStep && e.target.matches?.("input[type=range]")) dragEnd(); });
    // (a joint's slider double-clicked: back to where the body pose has it, one step of Undo)
    el.addEventListener("dblclick", e => {
      const t = e.target;
      if (!t.matches?.("input[type=range][data-sc-joint]") || t.disabled) return;
      const i = selSims()[0], a = act(i);
      if (!a?.sk || !a.start0 || a.sk.at[S.joint] === undefined) return;
      settle();
      const last = S.done.at(-1);   // (the double-click's first click made a step of its own: one step for both)
      if (last?.kind === "joint:" + i && Date.now() - (last.at || 0) < 800 && !held()) { S.done.pop(); stopPlay(); dragStep = {parts: last.parts, kind: last.kind, before: last.before}; }
      else if (!dragStart(["s" + i], "joint:" + i)) return;
      const b = a.sk.at[S.joint], q0 = a.start0.q[b], hinge = !isPet(a) && M.limitOf(S.joint)?.hinge;
      setJointValue(a, +t.dataset.scJoint, hinge ? 2 * Math.atan2(q0[0] * (q0[3] < 0 ? -1 : 1), Math.abs(q0[3])) / deg : 0); afterJoint(a); dragEnd();
    });
    el.addEventListener("keyup", e => { if (dragStep && e.target.matches?.("input[type=range]")) dragEnd(); });
    el.addEventListener("toggle", e => {
      const d = e.target.closest?.("[data-sc-fold]"); if (!d) return;
      const f = store.get("scFolds", {}); f[d.dataset.scFold] = d.open; store.set("scFolds", f);
    }, true);
  }
  // (0.22) Add a Sim and Add a household from any neighbourhood: its Sims are fetched once when it's chosen
  const hoodPick = h => (typeof hoods !== "undefined" && hoods.length > 1)
    ? field("Neighbourhood", `<select id="scAddHood">${hoods.map(x => `<option value="${esc(x.id)}"${x.id === h ? " selected" : ""}>${esc(x.name)}${x.id === S.scene.hood ? " (this scene's)" : ""}</option>`).join("")}</select>`) : "";
  let addTok = 0;
  let addBoxCC = null;   // (the open Add box's way to take the Downloads furniture once it's read: Find and the focus stay)
  async function addDialog(kind, hood = store.get("scAddHood", "") || S.scene.hood, fromList = false) {
    if (typeof hoods === "undefined" || !hoods.some(x => x.id === hood)) hood = S.scene.hood;
    const tok = ++addTok;
    let d = hoodNow(hood);   // (the open neighbourhood, or one already fetched: the box opens at once)
    if (!d) try { d = await hoodData(hood); } catch (e) { store.set("scAddHood", ""); if (tok !== addTok || !S.open) return; toast(`Couldn't open ${hoodLabel(hood)}: ${(e.message || "it didn't answer").replace(/\.$/, "")}. Try again.`, true); hood = S.scene.hood; d = data; }
    // (fetched meanwhile: only the latest choice counts, and only while Scene, and the box it came from, are open)
    if (tok !== addTok || !S.open || (fromList && $("#scDialog").hidden)) return;
    const byGuid = new Map(d.sims.map(x => [x.guid, x]));
    const wireHood = box => { const h = box.querySelector("#scAddHood"); if (h) h.onchange = () => { store.set("scAddHood", h.value === S.scene.hood ? "" : h.value); addDialog(kind, h.value, true); }; };
    const here = hood === current;
    if (kind === "family") {
      const fams = (d.families || []).filter(f => f.household && f.members.some(g => { const s = byGuid.get(g); return s && f3dAble(s); }))
        .sort((a, b) => a.name.localeCompare(b.name));
      // (G2) the legacy family's founder and each generation's heir, oldest generation first (the tracker's Legacy
      // view: legacyAuto, the open neighbourhood's only); those who have died come as ghosts
      const lg = here && typeof legacyAuto === "function" ? [...legacyAuto()].filter(([, v]) => v.role === "Founder" || v.role === "Heir").sort((a, b) => a[1].gen - b[1].gen) : [];
      const lgSims = lg.map(([g]) => byGuid.get(g)).filter(Boolean), lgAble = lgSims.filter(sceneAble), lgGone = lgAble.filter(x => x.dead);
      const legacyRow = lgAble.length ? `<li class="sc-row"><div><b>A legacy line-up</b><small>${esc(lgAble.map(x => x.first).join(", "))}, founder first`
        + `${lgGone.length ? `; ${esc(lgGone.map(x => x.first).join(", "))} as ${lgGone.length > 1 ? "ghosts" : "a ghost"}` : ""}</small></div>`
        + `<button type="button" class="btn small primary" data-sc-legacy="${lgAble.map(x => x.guid).join(",")}">Add</button></li>` : "";
      // (0.35) a couple and their children (from the family tree; those living and able to be drawn), set out as a family
      const couples = [], seenPair = new Set();
      for (const s of d.sims) {
        if (s.dead || !f3dAble(s)) continue;
        for (const g of s.tree?.spouses || []) {
          const o = byGuid.get(g), key = [s.guid, g].sort().join(",");
          if (!o || o.dead || !f3dAble(o) || seenPair.has(key)) continue;
          seenPair.add(key);
          const theirs = new Set(o.tree?.children || []), kids = [...new Set(s.tree?.children || [])].filter(c => theirs.has(c)).map(c => byGuid.get(c)).filter(c => c && !c.dead && f3dAble(c));   // (the children they had together)
          if (kids.length && kids.length <= 30) couples.push([s, o, kids]);
        }
      }
      couples.sort((a, b) => fullName(a[0]).localeCompare(fullName(b[0])));
      const coupleRows = couples.map(([s, o, kids]) => `<li class="sc-row"><div><b>${esc(s.first)} and ${esc(o.first)} with their children</b><small>${esc(kids.map(c => c.first).join(", "))}</small></div>`
        + `<button type="button" class="btn small primary" data-sc-fam2="${[s, o, ...kids].map(x => x.guid).join(",")}">Add</button></li>`).join("");
      return dialog("Add a household", hoodPick(hood) + (fams.length || legacyRow || coupleRows ? `<ul class="sc-list">` + legacyRow + coupleRows + fams.map(f => {
        const ms = f.members.map(g => byGuid.get(g)).filter(s => s && f3dAble(s));
        return `<li class="sc-row"><div><b>${esc(f.name)}</b><small>${esc(ms.map(s => s.first).join(", "))}</small></div><button type="button" class="btn small primary" data-sc-fam="${ms.map(s => s.guid).join(",")}">Add</button></li>`;
      }).join("") + `</ul>` : `<p class="hint">No households with Sims who can be drawn.</p>`), box => {
        wireHood(box);
        box.querySelectorAll("[data-sc-fam]").forEach(b => b.onclick = () => { closeDialog(); addSims(b.dataset.scFam.split(","), hood); });
        box.querySelectorAll("[data-sc-fam2]").forEach(b => b.onclick = async () => {   // (0.35: the family layout, tallest at the back)
          const gs = b.dataset.scFam2.split(","); closeDialog();
          if (!await addSims(gs, hood)) return;   // (nobody added: the Sims already there stay where they were put)
          S.sel = gs.map(g => S.scene.sims.findIndex(r => sameSim(r, g, hood) && !r.age)).filter(i => i >= 0).map(i => "s" + i);
          if (S.sel.length > 1) await arrange("family");
          S.sel = []; render(); fit();
        });
        box.querySelector("[data-sc-legacy]") && (box.querySelector("[data-sc-legacy]").onclick = async () => {
          const gs = box.querySelector("[data-sc-legacy]").dataset.scLegacy.split(","); closeDialog();
          await addSims(gs, hood);
          S.sel = gs.map(g => S.scene.sims.findIndex(r => sameSim(r, g, hood) && !r.age)).filter(i => i >= 0).map(i => "s" + i);
          if (S.sel.length > 1) await arrange("row");
          S.sel = []; render(); fit();
        });
      });
    }
    // (Part 7) one Add… for every kind of thing: Sims, photo Sims, pets and furniture in one list to search, each added
    // with one click; a household and a Sim from a photo from the buttons above it
    const able = d.sims.filter(f3dAble).sort((x, y) => (y.playable - x.playable) || fullName(x).localeCompare(fullName(y)));
    const inScene = new Set(S.scene.sims.filter(r => hoodOf(r) === hood).map(r => r.guid));
    const gone = d.sims.filter(x => x.dead && sceneAble(x)).sort((x, y) => fullName(x).localeCompare(fullName(y)));
    const pets = (d.pets || []).filter(sceneAble).sort((x, y) => x.first.localeCompare(y.first));
    const row = (attr, name, sub, off) => `<li><button type="button" class="sc-addrow" ${attr}${off ? " disabled" : ""} data-find="${esc((name + " " + sub).toLowerCase())}"><b>${esc(name)}</b><small>${esc(sub)}${off ? " · in the scene" : ""}</small></button></li>`;
    const group = (title, rows) => rows ? `<div class="sc-addgrp"><h4>${title}</h4><ul class="sc-addlist">${rows}</ul></div>` : "";
    const sims = list => list.map(x => row(`data-sc-addsim="${x.guid}"`, fullName(x), x.age || "", inScene.has(x.guid))).join("");
    const cc = ccPieces();
    const body = hoodPick(hood)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scAddFam">A household…</button><button type="button" class="btn small" id="scAddPhoto">A Sim from a photo…</button></div>`
      + `<label class="sc-field"><span class="sr">Find</span><input type="search" id="scAddFind" placeholder="Find a Sim, pet or piece of furniture" aria-label="Find a Sim, pet or piece of furniture"></label>`
      + `<div class="sc-addbox" id="scAddList">`
      + group("In your households", sims(able.filter(x => x.playable)))
      + group("Townies and other Sims", sims(able.filter(x => !x.playable)))
      + group("Sims who have died (as ghosts)", sims(gone))
      + group("My photo Sims", (PH.sims || []).map(x => row(`data-sc-addphoto="${x.id}"`, x.name, "Photo Sim", S.scene.sims.some(r => r.guid === x.id))).join(""))
      + group("Pets", pets.map(x => row(`data-sc-addsim="${x.guid}"`, x.first, x.species || "Pet", inScene.has(x.guid))).join(""))
      + group("Furniture", furniture().map(([k, t]) => row(`data-sc-additem="${k}"`, t, "", false)).join("")
        + row(`data-sc-additem="+dining"`, "A dining set", "Table and four chairs", false)
        + SECTIONALS.map(([k, t]) => row(`data-sc-additem="+sectional-${k}"`, "A sectional sofa", t, false)).join(""))
      + `<div id="scAddCC">${group("Furniture from your Downloads", cc.map(p => row(`data-sc-additem="+cc-${p.id}"`, p.label, "", false)).join(""))}</div>`
      + `<p class="hint" id="scAddNone" hidden>Nothing here matches.</p></div>`;
    dialog("Add to the scene", body, box => {
      wireHood(box);
      box.querySelector("#scAddFam").onclick = () => addDialog("family", hood, true);
      box.querySelector("#scAddPhoto").onclick = () => photoDialog();
      const find = box.querySelector("#scAddFind");
      find.oninput = () => {
        const q = find.value.trim().toLowerCase();
        let any = false;
        box.querySelectorAll(".sc-addgrp").forEach(g => {
          let n = 0;
          g.querySelectorAll(".sc-addrow").forEach(b => { const on = !q || b.dataset.find.includes(q) || g.querySelector("h4").textContent.toLowerCase().includes(q); b.parentElement.hidden = !on; if (on) n++; });
          g.hidden = !n; any ||= !!n;
        });
        box.querySelector("#scAddNone").hidden = any;
      };
      box.querySelectorAll("[data-sc-addsim]").forEach(b => b.onclick = () => { closeDialog(); addSims([b.dataset.scAddsim], hood); });
      box.querySelectorAll("[data-sc-addphoto]").forEach(b => b.onclick = () => { closeDialog(); addPhoto(b.dataset.scAddphoto); });
      const wireItems = el => el.querySelectorAll("[data-sc-additem]").forEach(b => b.onclick = () => {
        const k = b.dataset.scAdditem; closeDialog();
        return k === "+dining" ? addDiningSet() : k.startsWith("+sectional-") ? addSectional(k.slice(11)) : k.startsWith("+cc-") ? addCC(k.slice(4)) : addItem(k);
      });
      wireItems(box);
      addBoxCC = () => {   // (only its own group drawn again, filtered by what's typed)
        const at = box.querySelector("#scAddCC"); if (!at || !box.isConnected) return;
        at.innerHTML = group("Furniture from your Downloads", (S.ccPieces || []).map(p => row(`data-sc-additem="+cc-${p.id}"`, p.label, "", false)).join(""));
        wireItems(at);
        if (find.value.trim()) find.oninput();
      };
      requestAnimationFrame(() => find.isConnected && find.focus());
    });
  }

  function keysCard() {
    const rows = [["Ctrl+Z", "Undo"], ["Ctrl+Y or Ctrl+Shift+Z", "Redo"], ["Ctrl+S", "Save scene"], ["V, P, L", "Select, Pose, Look"],
                  ["Delete", "Remove what's selected from the scene"], ["Esc", "Close a box, clear the selection, then close Scene"],
                  ["Arrow keys or W A S D", "Slide the view (on the picture)"], ["Q and E", "Turn the view"], ["Page Up and Page Down", "Tilt the view"],
                  ["+ and −", "Zoom"], ["F", "Fit everyone in"], ["Home", "Back to the starting view"], ["Space", "Stop an interaction that's playing"],
                  ["Click the body (Pose)", "Choose the joint there: drag its rings, or the ball inside"],
                  ["Arrow keys, [ and ]", "Turn the chosen joint (Shift for 1°); R puts it back"],
                  ["Page Up and Page Down (on the rings)", "The joint before or after it"], ["Q (on the rings)", "Rings in the joint's own or the screen's directions"],
                  ["P (on a hand or foot)", "Pin it while you pose the rest"], ["Shift+drag or the wheel (on a hand or foot)", "Nearer or further away"],
                  ["Shift+click", "Select several"], ["Double-click", "Centre on a Sim or piece"], ["?", "This list"]];
    dialog("Keys and help", hintMore("Select a Sim or a piece in the picture or in In the scene, and the panel's tabs change it.",
        "Add Sims, pets and furniture with Add… in In the scene. The panel's tabs pose them, change their faces and looks, or make them dance; Save picture keeps a picture or a video, and File saves the scene.")
      + `<table class="sc-keys"><tbody>${rows.map(([k, w]) => `<tr><th scope="row"><kbd>${esc(k)}</kbd></th><td>${esc(w)}</td></tr>`).join("")}</tbody></table>`
      + `<details class="sc-about"><summary>About Studio${Studio.version ? " " + esc(Studio.version) : ""}</summary><div id="scDisk"></div><div id="scNews"><p class="hint">Loading…</p></div></details>`, box => {
      // (0.25) what Studio keeps in the tracker's data folder, with Clear for what's safe to let go
      const mb = n => n < 1e6 ? `${(n > 0 ? Math.max(1, Math.round(n / 1e3)) : 0).toLocaleString("en-GB")} KB` : `${(n / 1e6).toLocaleString("en-GB", {maximumFractionDigits: 1})} MB`;
      const CLEARS = {removed: "Clear", pictures: "Clear unused", videos: "Clear"};
      const disk = u => {
        const el = box.querySelector("#scDisk");
        if (!el || !u?.parts) return;
        el.innerHTML = `<h4>Studio's files: ${mb(u.total)}</h4><table class="sc-keys sc-disk"><tbody>` + u.parts.filter(([, , n]) => n > 0).map(([k, label, n]) =>
          `<tr><th scope="row">${esc(label)}</th><td>${mb(n)}</td><td>${CLEARS[k] ? `<button type="button" class="btn small" data-sc-clear="${k}">${CLEARS[k]}</button>` : ""}</td></tr>`).join("")
          + `</tbody></table><p class="hint">They're in the tracker's data folder; nothing here is in the game.</p>`;
        el.querySelectorAll("[data-sc-clear]").forEach(b => b.onclick = async () => {
          const what = b.dataset.scClear;
          // (deleted scenes go for good: a second click says so first)
          if (what === "removed" && !b.dataset.sure) { b.dataset.sure = "1"; b.textContent = "Clear for good? They can't be put back"; return; }
          b.disabled = true;
          // (pictures: the scene as it is now is kept first, and anything the scene or its Undo names stays)
          let keep = [];
          if (what === "pictures") { await autosave(true); keep = [...new Set(JSON.stringify([S.scene, S.done, S.undone]).match(/[0-9a-f]{16}/g) || [])]; }
          try { const r = await api("/api/studio/clear", {what, keep}); disk(r.usage); toast(r.gone ? "Cleared" : "Nothing to clear"); }
          catch (e) { b.disabled = false; toast(`Couldn't clear them: ${(e.message.replace(/\.$/, ""))}. Try again.`, true); }
        });
      };
      box.querySelector(".sc-about").addEventListener("toggle", async () => {
        try {
          const r = await api("/api/studio/info");
          disk(r.usage);
          box.querySelector("#scNews").innerHTML = r.whats_new.slice().reverse().map(([v, lines]) => `<h4>${esc(v)}</h4><ul>${lines.map(l => `<li>${esc(l)}</li>`).join("")}</ul>`).join("");
        } catch (e) { box.querySelector("#scNews").innerHTML = `<p class="hint">Couldn't load what's new: ${esc(e.message.replace(/\.$/, ""))}. Try again.</p>`; }
      }, {once: true});
    });
  }

  // ---- the keyboard: while Scene is open, its keys and nothing behind it
  const keys = e => {
    if (!S.open) return;
    const t = e.target, typing = t.matches?.("input[type=text], input[type=search], textarea"), inForm = t.matches?.("input, select, textarea");
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key, dlg = !$("#scDialog").hidden;
    e.stopPropagation();   // (the tracker's own single-key shortcuts don't reach the page behind)
    if (e.defaultPrevented) return;
    if (e.key === "Tab") return trapTab(e);
    if (e.key === "Escape") {
      e.preventDefault();
      if (typing && !dlg) { t.blur(); $("#scCv")?.focus({preventScroll: true}); return; }   // (0.74: Esc leaves a text box, as anywhere else; it doesn't close Scene)
      if (dlg) return closeDialog();
      if (S.menu) { const m = S.menu; S.menu = ""; sideAndTop(); $(`#${m}`)?.focus({preventScroll: true}); return; }
      if (S.joint && gizmoJoint()) { S.joint = ""; $("#scCv")?.focus({preventScroll: true}); return sideAndTop(); }
      if (S.sel.length) { S.sel = []; return sideAndTop(); }
      return close();
    }
    if (dlg) return;
    if ((e.ctrlKey || e.metaKey) && !typing) {
      if (k === "z" && !e.shiftKey) { e.preventDefault(); return step(true); }
      if (k === "y" || (k === "z" && e.shiftKey)) { e.preventDefault(); return step(false); }
      if (k === "s") { e.preventDefault(); return saveDialog(); }
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey || inForm) return;
    if (t.dataset?.scTab && /^(Arrow(Left|Right)|Home|End)$/.test(e.key)) {   // (the tabs, as tabs work: the arrow keys, Home and End move between them)
      const all = [...document.querySelectorAll("[data-sc-tab]")], n = all.indexOf(t);
      const next = e.key === "Home" ? all[0] : e.key === "End" ? all.at(-1) : all[(n + (e.key === "ArrowRight" ? 1 : all.length - 1)) % all.length];
      e.preventDefault(); S.rtab = next.dataset.scTab; store.set("scTab", S.rtab); right(); $(`#scTab-${S.rtab}`)?.focus(); return;
    }
    if (k === "?") { e.preventDefault(); return keysCard(); }
    if (k === "Delete") { e.preventDefault(); return removeSel(); }
    if (k === " " && S.playing) { e.preventDefault(); stopPlay(); return sideAndTop(); }
    const tool = {v: "move", p: "pose", l: "look"}[k];
    if (tool) { e.preventDefault(); S.tool = tool; store.set("scTool", tool); if (tool === "pose") S.rtab = "pose"; return sideAndTop(); }
    if (!S.view) return;
    const stp = 40;
    const act2 = {ArrowLeft: () => panBy(stp, 0), a: () => panBy(stp, 0), ArrowRight: () => panBy(-stp, 0), d: () => panBy(-stp, 0),
                  ArrowUp: () => panBy(0, stp), w: () => panBy(0, stp), ArrowDown: () => panBy(0, -stp), s: () => panBy(0, -stp),
                  q: () => viewTo(cam().yaw - 0.15), e: () => viewTo(cam().yaw + 0.15), PageUp: () => viewTo(cam().yaw, cam().pitch - 5), PageDown: () => viewTo(cam().yaw, cam().pitch + 5),
                  "+": () => zoomBy(1.15), "=": () => zoomBy(1.15), "-": () => zoomBy(1 / 1.15), f: () => fit(), Home: resetView}[k];
    if (!act2) return;
    if (/^(Arrow|Page|Home)/.test(e.key) && t.id !== "scCv") return;   // (elsewhere they move round the buttons)
    e.preventDefault(); act2(); redraw();
  };
  // a key pressed with the focus outside Scene (on the page behind, or nowhere): handled as Scene's, never the page's
  const outside = e => {
    if (!S.open || $("#studioScene")?.contains(e.target) || e.target.closest?.("#toast, #studioMaker")) return;   // (Make for the game, over Scene, has its own keys)
    e.stopPropagation();
    if (e.key === "Tab") { e.preventDefault(); $("#scCv")?.focus(); return; }
    keys(e);
  };
  function trapTab(e) {
    const root = !$("#scDialog").hidden ? $("#scDialog") : $("#studioScene");
    const all = [...root.querySelectorAll("button, select, input, [tabindex='0'], summary, a[href]")].filter(x => !x.disabled && x.offsetParent !== null);
    if (!all.length) return;
    const i = all.indexOf(document.activeElement);
    if (e.shiftKey && (i <= 0)) { e.preventDefault(); all.at(-1).focus(); }
    else if (!e.shiftKey && (i === all.length - 1 || i < 0)) { e.preventDefault(); all[0].focus(); }
  }
  let resizeT = 0;
  const onResize = () => { clearTimeout(resizeT); resizeT = setTimeout(() => { if (S.open) render(); }, 200); };

  // (0.74) While something plays, ask now and then whether the game's window is in front: the drawing rests then (the
  // clock, sounds and any recording go on), so the game keeps the graphics card. Only asked while playing.
  const FRONT_MS = 2000;
  async function checkFront() {
    if (!S.open || !S.playing || document.hidden) { S.gameFront = false; return; }
    const p = S.playing;
    let front = false;
    try { front = !!(await api("/api/studio/front")).game; } catch { front = false; }
    S.gameFront = front && S.open && S.playing === p;   // (a late answer after closing or stopping counts for nothing)
  }

  // ---------------------------------------------------------------- open and close
  async function open(opts = {}) {
    if (!data) return;
    if (opts.videos) {   // (1.07) Studio's Videos: Scene underneath, the video editor over it
      const {videos, ...rest} = opts;
      await open(rest);
      if (!S.open) return;
      try { await veLoad(); } catch (e) { return toast(`Couldn't open the video editor: ${lc(e.message)}. Try again.`, true); }
      return window.StudioVideos.open(typeof videos === "string" ? {id: videos} : {});
    }
    closePanel(true);
    const first = !S.open;
    S.returnTo = first ? document.activeElement : S.returnTo;
    S.open = true;
    S.lotList = null;   // (the lots read again each visit: one saved in the game meanwhile is listed)
    if (!PH.sims) photoSims().catch(() => {});   // (My photo Sims, for Add a Sim)
    S.tool = store.get("scTool", "move");
    if (first) {
      shell(); wire();
      window.addEventListener("keydown", outside, true);
      window.addEventListener("resize", onResize);
      S.timer = setInterval(() => autosave(), AUTOSAVE_MS);
      S.frontTimer = setInterval(checkFront, FRONT_MS);
    }
    if ((opts.scene || opts.guids?.length) && !S.scene) {
      // (0.45) nothing in memory (a Studio window just opened): the last scene as it was left, so starting another
      // still offers "Back to the last one" instead of quietly overwriting it
      try { const last = await api("/api/studio/autosave"); if (last?.scene && S.open) { S.scene = last.scene; S.id = last.id || ""; } } catch {}
      if (!S.open) return;
    }
    if (opts.scene) {   // (0.34) a kept picture's scene, from a Sim's page
      let got = null;
      try { got = await api(`/api/studio/scene?id=${encodeURIComponent(opts.scene)}`); } catch (e) { got = {error: e.message}; }
      if (!S.open) return;
      const prev = S.scene && (S.scene.sims.length || S.scene.items.length) && S.id !== opts.scene ? {doc: sceneDoc(), id: S.id} : null;
      if (got?.scene && await openDoc(got.scene, opts.scene)) {
        if (prev) toast("Opened the picture's scene.", false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
        return;
      }
      if (!got?.scene) toast(`Couldn't open that picture's scene: ${lc(got?.error || "it isn't saved any more").replace(/\.$/, "")}. Try again.`, true);
      if (S.scene?.hood === current) { shell(); S.viewKey = ""; await freshen(); return refresh(); }
      await openDoc(blank(), "", true);
      return;
    }
    if (opts.guids?.length || opts.photos?.length) {   // from Faces, a Sim's page or a household: a new scene with them; (B) photo Sims too, from Babies
      const prev = S.scene && (S.scene.sims.length || S.scene.items.length) ? {doc: sceneDoc(), id: S.id} : null;
      if (!await openDoc(blank())) return;
      // (Part 7) everyone who arrived together is selected, with Together open for two or more: each as soon as
      // they're in the scene, still getting ready (round 2), not once they've all loaded
      S.arriving = true; S.arriveSel = "";
      try {
        if (opts.guids?.length) await addSims(opts.guids.filter(g => sceneAble(whoOf(g))));
        for (const id of opts.photos || []) await addPhoto(id);
        if (opts.kids?.length) { await addKids(opts.kids); render(); fit(); }
      } finally { S.arriving = false; }
      if (S.open) sideAndTop();
      if (prev) toast("Started a new scene.", false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
      return;
    }
    if (S.scene?.hood === current) { shell(); S.viewKey = ""; await freshen(); return refresh(); }   // (back to the one open before)
    // the last scene, as it was left (kept every few seconds, so it survives a crash too)
    let last = null;
    try { last = await api("/api/studio/autosave"); } catch {}
    if (!S.open) return;
    if (last?.error) toast(last.error, true);
    if (last?.scene && last.scene.hood === current && (last.scene.sims.length || last.scene.items.length)) {
      if (await openDoc(last.scene)) { S.dirty = true; toast("Your last scene, as you left it."); }
    } else {
      await openDoc(blank(), "", true);
      // (Part 9) the last scene is another neighbourhood's: said, with a way back, before a new one takes its place
      const away = last?.scene?.hood && last.scene.hood !== current && (last.scene.sims?.length || last.scene.items?.length) && hoods.find(x => x.id === last.scene.hood);
      if (away && S.open) toast(`Your last scene is in ${away.name}.`, false, 0, {action: {label: "Open it", run: () => openDoc(last.scene)}});
      // (phase 3.3) a new scene while the game plays a household here starts with them, on their lot
      else if (S.open) { const hh = await playedHousehold(); if (hh && S.open && !S.scene.sims.length) await bringPlayed(hh); }
    }
    liveReading(); LV.asking?.then(() => { if (S.open) sideAndTop(); });   // (phase 3.3: what the game is doing, under Light)
  }
  // (Part 9) Scene opened again on the scene still in memory: a Sim whose neighbourhood was read again since (saved in
  // the game) is fetched again, keeping their pose where it still fits them
  async function freshen() {
    const mine = a => a.read && !a.rec.kid && !a.rec.photo && !a.busy;
    for (const h of new Set(S.actors.filter(mine).map(a => hoodOf(a.rec)))) { try { await hoodData(h); } catch {} }
    if (!S.open) return;
    for (const a of S.actors) {
      if (!mine(a)) continue;
      const h = hoodOf(a.rec), sim = whoOf(a.rec.guid, h);
      if (!hoodNow(h) || readOf(h, sim) === a.read) continue;
      if (a.sk) a.pending = {q: a.sk.q.map(x => x.slice()), t: a.sk.t.map(x => x.slice())};
      a.sim = sim; a.stage = null; a.sk = null; a.read = ""; a.err = "";
    }
  }
  function forMaker(what) {
    if (!S.open) return;
    if (what === "photo") photoDialog();
    else if (what === "song") songDialog();
  }
  async function close() {
    STORY.shots = []; STORY.title = "";   // (0.36: the story page's shots last while Scene is open)
    if (S.kidPairs === false) S.kidPairs = null;   // (0.37: the interaction lists asked for again next time)
    if (!S.open) return;
    stopPlay(); soundStop(); mvStopAll(); faceModelClose();
    S.capDraft = null;
    if (S.refVideo) { URL.revokeObjectURL(S.refVideo.url); S.refVideo = null; }
    S.open = false;
    HOODS.clear();   // (other neighbourhoods' Sims fetched again next time: their newest saves)
    const saved = autosave(true);   // (the scene stays in memory; the window goes now)
    clearInterval(S.timer); clearInterval(S.frontTimer); S.gameFront = false;
    window.removeEventListener("keydown", outside, true);
    window.removeEventListener("resize", onResize);
    S.view?.close(); S.view = null; S.viewKey = ""; S.viewSize = "";
    $("#studioScene")?.remove();
    document.body.classList.remove("studio-scene-open");
    if (S.returnTo?.isConnected) S.returnTo.focus(); else $("#main")?.focus({preventScroll: true});
    if (window.Studio?.closed && !S.elsewhere) Promise.resolve(saved).finally(() => window.Studio.closed());   // (0.45: Studio's own window goes with Scene, once its copy is kept)
    S.elsewhere = false;
  }
  window.StudioScene = {set photoBrowPick(v) { PH.browPick = v; }, browPatch, photoBrow, get photoRounds() { return PH.rounds; }, set photoRounds(v) { PH.rounds = v; }, set photoGain(v) { PH.gain = v; }, set photoTries(v) { PH.tries = v; }, set photoLimit(v) { PH.limit = v; }, set photoSearchHold(v) { PH.searchHold = v; }, set photoSearchSig(v) { PH.searchSig = v; }, set photoTemplates(v) { PH.templates = v; }, set photoSmile(v) { PH.smile = v; }, set photoEyeSpan(v) { PH.eyeSpan = v; }, set photoAvgOverride(v) { PH.avgOverride = v; }, set photoSeed(v) { PH.seed = v; }, set photoExpr(v) { PH.expr = v; }, set photoRefine(v) { PH.refine = v; }, set photoLmFit(v) { PH.lmFit = v; }, set photoLmRidge(v) { PH.lmRidge = v; }, set photoLmReg(v) { PH.lmReg = v; }, set photoPointRounds(v) { PH.pointRounds = v; }, set photoPointGain(v) { PH.pointGain = v; }, set photoLmAim(v) { PH.lmAim = v; }, set photoAimGain(v) { PH.aimGain = v; }, set photoDistinct(v) { PH.distinct = v; }, set photoCarry(v) { PH.carry = v; }, set photoStyleGain(v) { PH.styleGain = v; }, set photoFewTop(v) { PH.fewTop = v; }, set photoFewPush(v) { PH.fewPush = v; }, set photoFewKeep(v) { PH.fewKeep = v; }, set photoSimsStyle(v) { PH.simsStyle = v; }, set photoStyleLimit(v) { PH.styleLimit = v; }, set photoBestRound(v) { PH.bestRound = v; }, set photoGameColours(v) { PH.gameColours = v; }, set photoGameSkin(v) { PH.gameSkin = v; }, set photoAreaSkin(v) { PH.areaSkin = v; }, set photoAreaEyes(v) { PH.areaEyes = v; }, set photoCustomSkinMinL(v) { PH.customSkinMinL = v; }, set photoMoreW(v) { PH.moreW = v; }, set photoDepthW(v) { PH.depthW = v; }, set photoYawSign(v) { PH.yawSign = v; }, set photoMoreExpr(v) { PH.moreExpr = v; }, set photoMoreQ(v) { PH.moreQ = v; }, set photoShineWB(v) { PH.shineWB = v; }, set photoHairMid(v) { PH.hairMid = v; }, set photoHairMidLo(v) { PH.hairMidLo = v; }, set photoHairMidHi(v) { PH.hairMidHi = v; }, set photoHairMidTable(v) { GAME_HAIR_LAB_MID = v; }, set photoRefMode(v) { PH.refMode = v; }, set photoColourLead(v) { PH.colourLead = v; }, set photoLitTones(v) { PH.litTones = v; }, litTones, set photoSexW(v) { PH.sexW = v; }, set photoSexGuess(v) { PH.sexGuess = v; }, guessSex, set photoShineK(v) { PH.shineK = v; }, set photoMoreQW(v) { PH.moreQW = v; }, set photoHairTurnSign(v) { PH.hairTurnSign = v; }, get photoViews() { return PH.views; }, set photoMakeupSuggest(v) { PH.makeupSuggest = v; }, set photoBeardSuggest(v) { PH.beardSuggest = v; }, set photoGlassesSuggest(v) { PH.glassesSuggest = v; }, set photoGlassesLook(v) { PH.glassesLook = v; }, set photoAccOn(v) { PH.accOn = v; }, get photoStats() { return PH.stats; }, get photoFit() { return PH.open?.spec?.fit ? {...PH.open.spec.fit} : null; }, get photoStyle() { return PH.open?.spec?.style || ""; }, get photoHshape() { return PH.open?.spec?.hshape || null; }, get photoSpec() { return PH.open?.spec ? JSON.parse(JSON.stringify(PH.open.spec)) : null; }, set photoScore(v) { PH.score = v; }, get photoTries() { return PH.tries; }, faceFeatures, faceAlike, closeDialog: () => closeDialog(), photoColours, makeupColours, makeupTable, suggestLipstick, suggestBeard, glassesReading, glassesKind, glassesFrom, accTable, segModel, beardList: BEARDS, open, close, get state() { return S; }, get sound() { return SND; }, get lastFrames() { return MV.frames; }, get copying() { return MV; }, oneEuro, camTrackAt, cameraFrom, jointLabels, get motionReports() { return MOTION_REPORTS; }, captureBench, bodyPoints, sanePose, faceFrom, faceMoveModel, gameFace, gameHands, findCuts, cutsFrom, greyOf, framesDecoded, capture: CAPTURE, backgroundMoves, lotSceneDialog, copyDialog, musicVideo, addAndSit, cameraPose, poseRest, balanceHint, playMove, holdMove, setSetting, soundDialog, speakerOf, motionDialog, photoDialog, wardrobeDialog, headMap, lay, sliderLabel, faceModel, drawHead, motionFrom, moved, follow, cleanTrack, poseModel, sceneDoc, step, addSims, addItem, openDoc, heldRig, smoothFix, fixMetrics, fixAdvice, movedOne, findFaces, blank, suspectFrames, gameDance, gameDanceStop, gdSeedKey, liveParts: {gameStateOf, weatherNow, gdSkill, tiredFace, gameLights, gameSky, lightUp, playedHousehold, set live(v) { LV.got = v; LV.at = performance.now(); }, fadeReset() { GS.at = 0; GS.seen = null; }}, gameDanceClip: (i, name, mirror) => gdClip(S.actors[i], name, mirror),
    skinMarks, marksOnHead, set photoMarkSet(v) { PH.markSet = v; }, set photoMarksFind(v) { PH.marksFind = v; }, set photoMarksOn(v) { PH.marksOn = v; }, set photoHairFringe(v) { PH.hairFringe = v; }, set photoHairSide(v) { PH.hairSide = v; }, set photoHairCrown(v) { PH.hairCrown = v; }, set photoHairTol(v) { PH.hairTol = v; }, set photoLookW(v) { PH.lookW = v; }, set photoLookLab(v) { PH.lookLab = v; },   // (Phase 2, 2.5: the skin marks exam)
    closestOutfits: (src, faces, sex, age = "Adult", say) => closestOutfits({src, faces, pick: 0, age, spec: {sex}}, say),   // (Phase 2, 2.4: the clothes exam)
    closestHair: async (cv, L, sex, hair, say, keep) => closestHair(Object.assign(keep || {}, {src: cv, L, spec: {sex, hair}}), await headMap(sex), say),
    // (13 Dec 2026) the same with a turned picture (turn, as drawHead's) and the picture face on beside it (more: [{cv, L,
    // yaw}], each searched at its own turn and the scores averaged)
    closestHairTurned: async (cv, L, sex, hair, turn, say) => closestHair({src: cv, L, spec: {sex, hair}}, await headMapAt(sex, "Adult", turn), say),
    closestHairAll: async (cv, L, sex, hair, more, say) => closestHairAll({src: cv, L, spec: {sex, hair}}, more.map(m => ({...m, src: m.cv, kind: "side"})), await headMap(sex), say),   // (0.67, D1: the bench's hairstyle exam; keep: an object given the photo's hair, for hairShape)
    hairShape: async (ph, key, truth) => { const was = PH.hairShape; PH.hairShape = true; try { ph.spec.style = key; return await hairShape(ph, key, truth); } finally { PH.hairShape = was; } },   // (0.67, D3: the bench)
    set photoHairHead(v) { PH.hairHead = v; },
    set photoHairShape(v) { PH.hairShape = v; }, set photoGreyHair(v) { PH.greyHair = v; },
    set photoHairRange(v) { PH.hairRange = v; },
    set photoHairK(v) { PH.hairK = v; },
    forMaker,   // (Make for the game: Sims from photos and songs open their Scene dialogs)
    // (0.75) what the music video maker (musicvideo.js) works with
    kit: {S, M, deg, blinkSeed, lipTrack, compose, fxOn, MOTION_FPS, MOTION_MAX, CAPTURE, act, simRec, isPet, shown, drawnItems, lights, lightUp, backdropOf, heldFollow, ghostOfActor, cam, tl, showAt, posed, express, draw, stopPlay,
          camUsual, seekTo, boxOf, hipOf, colourOf, photoPoseOnce, faceModelOnce, faceFeatures, secondLook, facingCheck, detailPass, stillCamera, mp4box, sendVideo,
          dialog, closeDialog, field, hintMore, busy, lc, spaceFor, sceneTitle, sideAndTop, findCuts, onBeat, naturalHands, gameHands, GAME_HANDS, danceLib, danceLibFrom, gameMoves, MATCH, pairMoves, closeTogether, copyTogether,
          // (1.07) and the video editor (videoedit.js, videomake.js)
          veLoad, camAt, lensDraw, lotView, lotWide: () => !!lotInfo(), ghostAt, playTimeline, soundsReady, soundUrl, audioCtx, isKid, sceneDoc, openDoc, held, refresh: () => render(), place}};
})();
