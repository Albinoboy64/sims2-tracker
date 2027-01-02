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
                 ["look", "Camera", "Drag to look round the scene (L)"]];
  const VIEWS = [["front", "Front", "Look at the selected Sim from the front"], ["side", "Side", "Look at the selected Sim from the side"],
                 ["top", "Top", "Look down from above"], ["close", "Close-up", "Close up on the selected Sim's face"],
                 ["cas", "Create-a-Sim", "The face as Create-a-Sim's camera shows it"],
                 ["portrait", "Game portrait", "Framed as the game's saved portraits are"],
                 ["fit", "Fit", "Fit everyone in (F)"]];
  const ZOOM = [0.3, 12], ZOOM_LOT = 0.045, GAP = 0.7, UNDO_MAX = Studio.UNDO, AUTOSAVE_MS = 5000;

// include scene/sims.js
// include scene/picture.js
// include scene/posing.js
// include scene/together_and_lots.js
// include scene/saving.js
// include scene/moves.js
// include scene/photo_sim.js
// include scene/photo_marks.js
// include scene/hair_match.js
// include scene/clothes_match.js
// include scene/clothes_colour.js
// include scene/makeup_colour.js
// include scene/glasses_match.js
// include scene/lens_match.js
// include scene/solid_match.js
// include scene/earring_match.js
// include scene/beard_match.js
// include scene/tone_ask.js
// include scene/new_sim.js
// include scene/copy_sim.js
// include scene/online.js
// include scene/looks.js
// include scene/copy_video.js
// include scene/game_style.js
// include scene/smooth.js
// include scene/copy_preview.js
// include scene/copy_box.js
// include scene/doing.js
// include scene/tubs.js
// include scene/bed_feet.js
// include scene/moving.js
// include scene/do_with.js
// include scene/pictures.js
// include scene/editing.js
// include scene/controls.js
// include scene/open_close.js
