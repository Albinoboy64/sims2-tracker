  // ---------------------------------------------------------------- A Sim from a photo (step 11)
  // MediaPipe's Face Landmarker finds 478 face points in the photo, in the page (the photo isn't kept or sent). The
  // same model finds them on the game's plain head, drawn here front on, which ties each point to a point of the
  // head; the tracker then fits Create-a-Sim's own sliders, within their ranges, so the head moves as the photo's face
  // differs from it. Colours are read from the photo and can be changed. Nothing is written to the game.
  const PH = {lm: null, lmP: null, pm: null, pmP: null, maps: new Map(), sims: null};
  // (1081: closed while it was still starting, it isn't kept: faceModelClose closes it when it's there)
  const keptOnce = (k, make) => PH[k + "P"] || (() => { const p = make().then(m => { if (PH[k + "P"] === p) PH[k] = m; return m; }, e => { if (PH[k + "P"] === p) PH[k + "P"] = null; throw e; }); return (PH[k + "P"] = p); })();
  // (1089) another photo chosen: a name that came from the photo before goes, one they typed is kept
  const nameAfter = (spec, raw) => spec && [raw, "A photo Sim"].includes(spec.name) ? {...spec, name: ""} : spec;
  // (2363) a photo chosen in the window of a Sim who's saved is someone else: a new photo Sim, in a window of their own. It took the
  // saved one's place, with nothing asked
  async function otherPerson(ph, f) {
    const name = ph.spec?.name || "The Sim";
    if (photoUnsaved(ph) && !await sure("Start another Sim?", `Your latest changes to <b>${esc(name)}</b> aren't saved, and starting another drops them.`, "Start another")) return;
    PH.nextFile = f;
    photoDialog();
    toast(`${name} stays saved. This photo starts a new Sim.`, false, 9000);
  }
  // another face in the photo; for a Sim who's saved, said first (and nothing asked on the way back to the face they're saved with)
  async function faceTaken(ph, k, run, no) {
    if (ph.id && k !== ph.savedPick && !await sure("Use the other face?", `<b>${esc(ph.spec?.name || "This Sim")}</b> is saved with Face ${ph.savedPick + 1}, and Save would change them to Face ${k + 1}. For a second Sim from the same photo, choose New Sim from a photo instead.`, "Use this face")) return no?.();
    ph.pick = k; ph.spec = ph.spec ? {...ph.spec, name: ph.spec.name} : null; run();
  }
  const faceModelOnce = () => {   // (one, however many ask at once; made again if the browser took its drawing context)
    if (PH.lm?.lost()) { try { PH.lm.close(); } catch {} PH.lm = null; PH.lmP = null; }
    return keptOnce("lm", faceModel);
  };
  // (0.67, B13) the pose model that finds the people in a photo: one, kept like the face model. One made and closed
  // for each photo left its memory to the browser's tidy-up, and a long visit ran out
  const photoPoseOnce = () => {
    if (PH.pm?.lost()) { try { PH.pm.close(); } catch {} PH.pm = null; PH.pmP = null; }
    return keptOnce("pm", () => mpAside("PoseLandmarker", poseOptions("IMAGE", 6)));
  };
  // (0.67, B13) every MediaPipe task in the page is made here, on a small canvas of its own. MediaPipe draws each
  // picture through a WebGL context on that canvas, even on the CPU. Closing a task frees its context at once: left
  // to the browser, closed tasks' contexts piled up (findFaces made five a call), and after a few hundred the
  // browser dropped the oldest live one, the shared face model's, which then gave the first picture's face for every
  // picture. lost() says whether that has happened to a task, so a kept one can be made again.
  async function mpTask(kind, options) {
    // (2054: MediaPipe's own words for a start that fails are "aborted(). Build with -sASSERTIONS for more info.")
    const failed = e => { console.warn("MediaPipe didn't start:", e); throw new Error("the part that reads faces and bodies didn't start. Press F5 to load the page again"); };
    const lib = await import("/studio/lib/vision_bundle.mjs").catch(failed);
    const cv = typeof OffscreenCanvas === "function" ? new OffscreenCanvas(1, 1) : document.createElement("canvas");
    let gl = null;
    const own = cv.getContext.bind(cv);
    cv.getContext = (type, ...rest) => { const c = own(type, ...rest); if (c && /webgl/.test(type)) gl = c; return c; };   // (MediaPipe's own context, never one made here)
    const t = await lib[kind].createFromOptions({wasmLoaderPath: "/studio/lib/vision_wasm_internal.js", wasmBinaryPath: "/studio/lib/vision_wasm_internal.wasm"},
      {...options, canvas: cv}).catch(failed);
    const close = t.close.bind(t);
    t.close = () => { try { close(); } finally { try { gl?.getExtension("WEBGL_lose_context")?.loseContext(); } catch {} gl = null; } };
    t.lost = () => !!gl?.isContextLost();
    return t;
  }
  // (49) one of MediaPipe's tasks off the page, in a worker of its own (mpworker.js), so a photo being read doesn't hold the
  // window up: detect and segment answer in their own time, and otherwise as the page's own task does (0.35 had only the pose
  // model there). Where a worker can't start, the page's own does it. Each picture is copied as it is when asked about.
  async function mpAside(kind, options) {
    mpAside.bad ||= new Set();
    if (typeof Worker === "function" && !mpAside.bad.has(kind)) {
      try {
        const w = await mpWorker({op: "make", kind, options});
        // (1081) a worker that dies, or says nothing for 12 seconds, isn't the end of the read: the page's own model takes over from that picture on
        let own = null, page = null, shut = false;
        const ask = async (fn, pic) => {
          if (!own) {
            try { const bmp = await createImageBitmap(pic), {got: g} = await w.ask({op: "run", fn, bmp}, [bmp], 12000);
              return fn === "segment" ? {categoryMask: g.mask ? {width: g.width, height: g.height, getAsUint8Array: () => g.mask} : undefined} : g; }
            catch (e) { if (shut || !w.dead()) throw e; console.warn(`${kind}'s worker stopped:`, e); }
          }
          const t = page = await (own ||= mpTask(kind, options).catch(e => { own = null; throw e; }));   // (1111: one that didn't start is tried again next time)
          if (shut) throw new Error("closed");
          return t[fn](pic);
        };
        return {detect: pic => ask("detect", pic), segment: pic => ask("segment", pic), aside: true, lost: () => shut || !!page?.lost(),
                close: () => { shut = true; w.close(); own?.then(t => t.close(), () => {}); }};
      } catch (e) { mpAside.bad.add(kind); console.warn(`${kind} in a worker:`, e); }
    }
    const t = await mpTask(kind, options);
    return {detect: async pic => t.detect(pic), segment: async pic => t.segment(pic), close: () => t.close(), lost: () => t.lost()};
  }
  function faceModelClose() {
    for (const k of ["lm", "pm"]) { const p = PH[k + "P"]; PH[k] = PH[k + "P"] = null; p?.then(m => { try { m.close(); } catch {} }, () => {}); }
    const sp = segP; segP = null; segM = null; sp?.then(m => { try { m.close(); } catch {} }, () => {});   // (0.48: the hair segmenter too)
    const fp = PH.fmP; PH.fmP = null; fp?.then(m => { try { m.close(); } catch {} }, () => {});   // (0.72c: and the photo's face shapes model)
  }
  // (640, 658, 28 Dec 2026) another face-on photo that is dim or smiling is left out of the face: on FEI's 36 people the right one was picked
  // 24 times from one photo, 16 with such a second one, 30 with turned ones (STAGE_LEDGER). It still counts for hair, clothes and colours.
  const leftOut = m => m.kind === "front" && !!m.L && !!m.q?.why?.some(w => w === "dim" || w === "smiling or talking");
  // (0.67) MediaPipe's lip points and the chin and jaw points below them: what a smile or an open mouth moves
  const MOUTH_POINTS = [0, 13, 14, 17, 37, 39, 40, 61, 78, 80, 81, 82, 84, 87, 88, 91, 95, 146, 178, 181, 185, 191, 267, 269, 270, 291, 308, 310,
                        311, 312, 314, 317, 318, 321, 324, 375, 402, 405, 409, 415, 18, 83, 313, 200, 199, 175, 152, 148, 176, 149, 377, 400, 378,
                        57, 287, 43, 273, 106, 335, 182, 406, 204, 424, 211, 431, 32, 262, 194, 418, 201, 421];
  const TONES = [[1, "Light"], [2, "Medium"], [3, "Tan"], [4, "Dark"]];
  // (0.70, B7) the game's make-up a photo Sim can wear (makeup.json, tools/make_makeup_table.py), loaded once
  const MAKEUP_KINDS = [["lipstick", "Lipstick"], ["eyeshadow", "Eyeshadow"], ["eyeliner", "Eyeliner"], ["blush", "Blush"]];
  let MAKEUP = null, MAKEUP_P = null, BEARD_SEEN = null;
  // (2428) whether this player's game has a piece of make-up: some came with a pack (photo_custom_items' "makeup"; none of it listed: not known)
  const gameHas = (cu, tex) => !cu?.game?.makeup?.length || cu.game.makeup.includes(tex);
  // (0.70c, B8) the game's glasses and jewellery (studio/accessories.json: per menu, each look and the game's items
  // for it at each life stage and sex, "3f"); off until the player ticks Glasses and jewellery
  let ACC = null, ACC_P = null;
  const ACC_MENUS = [["glasses", "Glasses"], ["earrings", "Earrings"], ["nose", "Nose"], ["necklace", "Necklace"]];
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
    const seg = await segModel(), mk = (await seg.segment(cv)).categoryMask;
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
  const photoCustomOf = sp => ({...(sp.skin ? {skin: sp.skin} : {}), ...(sp.eyeg ? {eyeg: sp.eyeg} : {}), ...(sp.hairg ? {hairg: sp.hairg} : {}), ...(Object.keys(sp.cmk || {}).length ? {cmk: sp.cmk} : {}), ...(Object.keys(sp.macc || {}).length ? {macc: sp.macc} : {})});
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
  const SLIDER_GROUPS = [["head", "Head", /^(face|forehead|cheeks|chkbones|fat$|pinch)/], ["brow", "Brows", /^brow/], ["eyes", "Eyes", /^eye/], ["nose", "Nose", /^nose/],
                         ["mouth", "Mouth", /^(mouth|lip)/], ["jaw", "Jaw and chin", /^(jaw|chin|underneck)/], ["ears", "Ears", /^ears/]];
  const SLIDER_WORDS = ["chkbones", "forehead", "nostrils", "rosebud", "concave", "convex", "straight", "corners", "eyelash", "bridge", "square", "orbit", "squint",
    "cheeks", "broad", "taper", "flare", "point", "angle", "shape", "scale", "thick", "width", "mouth", "narr", "moon", "wide", "weak", "strong", "brow", "arch", "back",
    "fwd", "roll", "down", "chin", "ears", "only", "eyes", "face", "short", "long", "small", "nose", "thin", "flat", "turn", "jaw", "lip", "big", "fat", "out", "tip",
    "rot", "in", "up", "z", "y", "l", "u"];
  const WORD_SAY = {chkbones: "cheekbones", fwd: "forward", narr: "narrow", z: "depth", y: "height", l: "lower", u: "upper", rot: "turn", rosebud: "rosebud"};
  // (plan 262) each of the game's sliders in words. Named for what it changes, not which way: the game's own names give
  // both ends run together ("noseconcaveconvex"). One a pack adds is still spelled out from its name (sliderLabel).
  const SLIDER_SAY = {browarchstraight: "Brow arch", browbackfwd: "Brow depth", broworbitshape: "Brow bone shape", browrolloutin: "Brow tilt", browupdown: "Brow height", browzscale: "Brow thickness",
    cheeksthinfat: "Cheek fullness", chkbonesfwdback: "Cheekbone depth", chkbonesupdown: "Cheekbone height", chkbonesweakstrong: "Cheekbone strength",
    chinbackfwd: "Chin depth", chinpointflat: "Chin point", chintaperflare: "Chin width", chinupdown: "Chin length", earsbigsmall: "Ear size",
    eyelashbigsmall: "Eyelash length", eyesbackfwd: "Eye depth", eyesbroadnarr: "Eye width", eyesinout: "Space between the eyes", eyesmoonshape: "Eye curve", eyesorbitupdown: "Eye socket height",
    eyesrolloutin: "Eye tilt", eyessmallbig: "Eye size", eyessquintwide: "Eye opening", eyesupdown: "Eye height",
    fat: "Face fullness", pinchorpullface: "Face depth", underneckupdown: "Under the chin",
    facelnarrwide: "Lower face width", faceunarrwide: "Upper face width", faceshortlong: "Face length", foreheadinout: "Forehead depth",
    jawbackfwd: "Jaw depth", jawnarrwide: "Jaw width", jawsquareangle: "Jaw squareness", lipzscale: "Lip height",
    mouthcornersdownup: "Mouth corner height", mouthcornersfwdback: "Mouth corner depth", mouthinout: "Mouth depth", mouthliprosebudl: "Lower lip shape", mouthliprosebudu: "Upper lip shape",
    mouthlipthickthinl: "Lower lip fullness", mouthlipthickthinu: "Upper lip fullness", mouthupdown: "Mouth height", mouthwidth: "Mouth width",
    nosearchscaley: "Nose arch", nosebackfwd: "Nose depth", nosebridgenarrwide: "Nose bridge width", noseconcaveconvex: "Nose bridge curve", noselongshort: "Nose length", nosenarrwide: "Nose width",
    nosenostrilsnarrwide: "Nostril width", nosesmallbig: "Nose size", nosetiprot: "Nose tip turn", nosetipturnupdown: "Nose tip tilt", nosetipupdown: "Nose tip height", noseupdown: "Nose height"};
  function sliderLabel(name) {
    let s = name.replace(/^uumod/, ""), out = [];
    if (SLIDER_SAY[s]) return SLIDER_SAY[s];
    while (s) {
      const w = SLIDER_WORDS.find(x => s.startsWith(x));
      if (!w) { out.push(s); break; }
      out.push(WORD_SAY[w] || w); s = s.slice(w.length);
    }
    const t = out.join(" ");
    return t.charAt(0).toUpperCase() + t.slice(1);
  }
  async function faceModel() {
    return mpAside("FaceLandmarker", {baseOptions: {modelAssetPath: "/studio/lib/face_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numFaces: 5, minFaceDetectionConfidence: 0.4});
  }
  // (0.19) every face in a photo, as [{L: 478 points in the whole photo's terms, box}], the biggest first. The face model
  // only finds faces that fill a good part of the picture, so the pose model finds the people first and each head is
  // looked at again, close (a square of about twice the head, drawn bigger)
  async function findFaces(src) {
    const fl = await faceModelOnce(), W = src.width, H = src.height, out = [];
    let people = 0;   // (2392: everyone the pose model sees, so a group's photo says whose face is used)
    const add = (L, mx, my, mw, mh) => {
      const pts = L.map(p => ({x: mx + p.x * mw, y: my + p.y * mh, z: p.z * mw}));
      const xs = pts.slice(0, 468).map(p => p.x), ys = pts.slice(0, 468).map(p => p.y), box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      const c = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2];
      if (out.some(o => Math.abs((o.box[0] + o.box[2]) / 2 - c[0]) < (o.box[2] - o.box[0]) / 2 && Math.abs((o.box[1] + o.box[3]) / 2 - c[1]) < (o.box[3] - o.box[1]) / 2)) return;
      out.push({L: pts, box});
    };
    for (const L of (await fl.detect(src)).faceLandmarks || []) add(L, 0, 0, 1, 1);
    let pm = null;
    try {
      pm = await photoPoseOnce();
      const crop = document.createElement("canvas"); crop.width = crop.height = 512;
      const g = crop.getContext("2d");
      for (const P of (await pm.detect(src)).landmarks || []) {
        people++;
        const head = P.slice(0, 11), xs = head.map(p => p.x * W), ys = head.map(p => p.y * H);
        const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 8), side = span * 2.6;
        const cx = (Math.max(...xs) + Math.min(...xs)) / 2, cy = (Math.max(...ys) + Math.min(...ys)) / 2, x0 = cx - side / 2, y0 = cy - side / 2;
        g.fillStyle = "#000"; g.fillRect(0, 0, 512, 512);
        g.drawImage(src, x0, y0, side, side, 0, 0, 512, 512);
        const got = (await fl.detect(crop)).faceLandmarks || [];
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
        const L = ((await fl.detect(crop)).faceLandmarks || [])[0];
        if (!L) continue;
        const pts = L.map(p => ({x: x0 / W + p.x * side / W, y: y0 / H + p.y * side / H, z: p.z * side / W}));
        if (Math.hypot((pts[1].x - o.L[1].x) * W, (pts[1].y - o.L[1].y) * H) > 0.15 * side) continue;   // (another face: kept as it was)
        const xs = pts.slice(0, 468).map(p => p.x), ys = pts.slice(0, 468).map(p => p.y);
        o.L = pts; o.box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      }
    }
    out.sort((a, b) => (b.box[2] - b.box[0]) * (b.box[3] - b.box[1]) - (a.box[2] - a.box[0]) * (a.box[3] - a.box[1]));
    return Object.assign(out, {people});
  }
  // (2392) the hairstyles found, those of a costume (a vampire's headdress, a bride's veil or tiara) after the ordinary ones: hair of that
  // outline is seldom under one, and the first is put on them by itself. They're still in the list
  const ordinaryFirst = hs => { const odd = x => /vampire|veil|tiara/i.test(x[1]); return [...hs.filter(x => !odd(x)), ...hs.filter(odd)]; };
  const why = (e, dflt = "the tracker didn't answer") => errWhy(e) || dflt;   // (a reason after "Couldn't X: "; D13: the page's own wording)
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
    if (segP) return segP;
    const p = segP = mpAside("ImageSegmenter", {baseOptions: {modelAssetPath: "/studio/lib/selfie_multiclass_256x256.tflite", delegate: "CPU"}, runningMode: "IMAGE",
                                               outputCategoryMask: true, outputConfidenceMasks: false})
      .then(m => { if (segP === p) segM = m; return m; }, e => { if (segP === p) segP = null; throw e; });   // (1081: closed while it was starting, it isn't kept)
    return p;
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
  // vendored in vendor/onnx and served from /studio/lib/ like MediaPipe's. How alike two faces look, as a number: the
  // cosine of their 128 features (OpenCV calls 0.36 and above the same person). Each face is laid on SFace's own
  // 112-pixel template by its eyes, nose tip and mouth corners (MediaPipe's points, as OpenCV lays YuNet's), RGB 0-255.
  // (audit of 8.47, item 49) an ONNX model run in a worker (ortworker.js), or here if no worker can start, as before.
  // Gives run(data, dims) => its first output. data is handed over: the caller makes a new one each time.
  async function ortModel(model) {
    let w = null;
    try {
      const pend = new Map();
      let n = 0;
      w = new Worker("/studio/ortworker.js", {type: "module"});
      const ask = (msg, move = []) => new Promise((ok, fail) => { pend.set(++n, [ok, fail]); w.postMessage({id: n, ...msg}, move); });
      w.onmessage = e => { const p = pend.get(e.data?.id); pend.delete(e.data?.id); if (p) e.data.err ? p[1](new Error(e.data.err)) : p[0](e.data); };
      w.onerror = e => { e.preventDefault?.(); for (const p of pend.values()) p[1](new Error("the picture model stopped")); pend.clear(); };
      await ask({op: "init", model});
      return {run: async (data, dims) => (await ask({op: "run", data, dims}, [data.buffer])).out};
    } catch (e) { w?.terminate(); console.warn("the picture model runs on the page:", e.message || e); }
    const ort = await import("/studio/lib/ort.wasm.min.mjs");
    ort.env.wasm.numThreads = 1; ort.env.wasm.proxy = false;
    ort.env.wasm.wasmPaths = {mjs: "/studio/lib/ort-wasm-simd-threaded.mjs", wasm: "/studio/lib/ort-wasm-simd-threaded.wasm"};
    const r = await fetch(model);
    if (!r.ok) throw new Error("the model's files are missing or changed");
    const session = await ort.InferenceSession.create(new Uint8Array(await r.arrayBuffer()), {executionProviders: ["wasm"]});
    return {run: async (data, dims) => (await session.run({[session.inputNames[0]]: new ort.Tensor("float32", data, dims)}))[session.outputNames[0]].data};
  }
  let sfP = null;
  const sfaceModel = () => (sfP ||= ortModel("/studio/lib/face_recognition_sface_2021dec_int8.onnx").catch(e => { sfP = null; throw e; }));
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
  // (1221) Skin tone and hair colour from the whole face: a straight-line rule (photo_look.json) on what the first of the
  // music video's look models (OSNet-AIN, trained to see past the light) makes of the face alone and of the whole head,
  // each as it is and mirrored. A few spots of skin can't tell pale skin in a dim room from dark skin in good light;
  // this can more often (STAGE_LEDGER, 1221). Gives {tone, skin: each tone's score, grey, light, dark}, or {drawn} for a
  // picture of a Sim, which it reads badly and the pixels read well. Fitted on FairFace's photos (CC BY 4.0).
  const LOOK_CROPS = [[0.06, 0.06, 0.06], [0.45, 0.6, 0.12]];   // (margins beside, above and below the face's box)
  let wholeP = null, wholeRuleP = null;
  const wholeModel = () => (wholeP ||= ortModel("/studio/lib/osnet_ain_x1_0.onnx").catch(e => { wholeP = null; throw e; }));
  const wholeRule = () => (wholeRuleP ||= fetch("/studio/photo_look.json").then(r => { if (!r.ok) throw new Error("the colour rule is missing"); return r.json(); }).catch(e => { wholeRuleP = null; throw e; }));
  async function wholeFeatures(src, L) {
    const model = await wholeModel(), xs = L.map(p => p.x * src.width), ys = L.map(p => p.y * src.height), N = 128 * 256, out = [];
    const x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0, h = Math.max(...ys) - y0;
    const mean = [0.485, 0.456, 0.406], sd = [0.229, 0.224, 0.225];
    for (const mirror of [false, true]) {
      const both = [];
      for (const [side, above, below] of LOOK_CROPS) {
        const cv = document.createElement("canvas");
        cv.width = 128; cv.height = 256;
        const g = cv.getContext("2d", {willReadFrequently: true});
        g.fillStyle = "#808080"; g.fillRect(0, 0, 128, 256);
        if (mirror) { g.translate(128, 0); g.scale(-1, 1); }
        g.drawImage(src, x0 - side * w, y0 - above * h, w * (1 + 2 * side), h * (1 + above + below), 0, 0, 128, 256);
        const d = g.getImageData(0, 0, 128, 256).data, x = new Float32Array(3 * N);
        for (let q = 0; q < N; q++) for (let c = 0; c < 3; c++) x[c * N + q] = (d[4 * q + c] / 255 - mean[c]) / sd[c];
        const f = await model.run(x, [1, 3, 256, 128]), n = Math.hypot(...f) || 1;
        for (const v of f) both.push(v / n);
      }
      out.push(both);
    }
    return out;
  }
  // read: what the pixels read, which the rules weigh too ({seg, skin, hair}: the face's skin as the segmenter finds it,
  // the skin's areas and the hair, each as Lab). Two tones that score nearly the same are averaged, as a guess three
  // tones out looks far worse than one out.
  // (1296) Numbers the rule wasn't made for (the wrong count, or not numbers at all) are an error, which leaves the photo to the
  // pixels; so does a face no tone fits (every score 0 or less, two of them close), by giving no tone.
  // (1297) A small face is read as any other: on 116 portraits left out of the fit and shrunk to 40, 24 and 14 pixels between the eyes'
  // corners, the tone was right 79, 75 and 75 times (79 at full size) and the pixels' 67, 62 and 57. Under 10s aren't measured.
  async function wholeGuess(src, L, read, feats = null) {
    const rule = await wholeRule(), fs = feats || await wholeFeatures(src, L);
    const sound = v => v?.length && [...v].every(Number.isFinite);
    if (!fs.length || fs.some(f => f.length !== rule.drawn.w[0].length || !sound(f)) || ![read.seg, read.skin, read.hair].every(c => c?.length === 3 && sound(c))) throw new Error("the model's numbers aren't as the colour rule expects");
    const beside = (r, labs) => labs.flatMap(c => [c[0] / 50, c[1] / 20, c[2] / 20]).map(v => v * r.beside);
    const score = (r, add) => r.w.map((w, k) => fs.reduce((t, f) => t + f.concat(add).reduce((s, v, i) => s + v * w[i], 0) * r.scale + r.b[k], 0) / fs.length);
    if (score(rule.drawn, [])[0] > 0) return {drawn: true};
    const s = score(rule.skin, beside(rule.skin, [read.seg, read.skin])), [k, n, g, l] = score(rule.hair, beside(rule.hair, [read.hair]));
    const [first, second] = [...s].sort((a, b) => b - a), up = s.map(v => Math.max(0, v)), sum = up.reduce((t, v) => t + v, 0);
    if (first - second < rule.skin.close && !(sum > 0)) return {unsure: true};
    const tone = first - second >= rule.skin.close ? 1 + s.indexOf(first) : Math.max(1, Math.min(4, Math.round(up.reduce((t, v, i) => t + v * (i + 1), 0) / sum)));
    return {tone, skin: s, grey: g >= Math.max(k, n, l) + rule.hair.grey, light: l >= Math.max(k, n) - rule.hair.blond, greyer: g > l, dark: k - (rule.hair.brown || 0) >= n ? "black" : "brown"};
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
    const model = await sfaceModel(), W = src.width, H = src.height, pt = k => [L[k].x * W, L[k].y * H];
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
      const f = await model.run(x, [1, 3, 112, 112]), n = Math.hypot(...f) || 1;
      for (let q = 0; q < 128; q++) sum[q] += f[q] / n;
    }
    const n = Math.hypot(...sum) || 1;
    return Float32Array.from(sum, v => v / n);
  }
  const faceAlike = (a, b) => a && b ? a.reduce((t, v, k) => t + v * b[k], 0) : -1;
  // the photo's hair as the grid over the plain head's picture: {hair, known} (one byte a cell)
  async function photoHair(src, L, map) {
    const seg = await segModel(), res = await seg.segment(src), mk = res.categoryMask;
    try {
      const W = mk.width, H = mk.height, cls = mk.getAsUint8Array();
      const P = [], R = [];
      for (let k = 0; k < Math.min(468, L.length, map.L.length); k++) { P.push([L[k].x * src.width, L[k].y * src.height]); R.push([map.L[k][0], map.L[k][1]]); }
      const [c, s, tx, ty] = laySimilar(P, R), q = c * c + s * s || 1;
      const G = HAIR_GRID, cell = PH_SIZE / G, hair = new Uint8Array(G * G), known = new Uint8Array(G * G), skin = new Uint8Array(G * G), tint = new Float32Array(3 * G * G);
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
        known[y * G + x] = 1; hair[y * G + x] = k === 1 ? 1 : 0; skin[y * G + x] = k === 2 || k === 3 ? 1 : 0; if (img) { const o = 4 * (Math.floor(py) * src.width + Math.floor(px)); for (let n = 0; n < 3; n++) tint[3 * (y * G + x) + n] = img[o + n]; }   // (class 1: hair; 2 and 3: the body's skin and the face's)
        if (grey && k >= 4 && (y + 0.5) * cell < top && (x + 0.5) * cell > left && (x + 0.5) * cell < right && greyAt(px, py)) hair[y * G + x] = 1;   // (4 clothes, 5 other; not 3, face skin: a brown crop's shading is grey too)
      }
      return {hair, known, skin, tint};
    } finally { mk?.close?.(); res?.close?.(); }
  }
  // ---- (0.50) the closest outfits to a photo: the person's top and bottom colours and how much of each upper arm,
  // forearm, thigh and shin their clothes cover (the segmenter's clothes against its skin, read along the pose model's
  // limbs), against each outfit's own (studio_server.outfit_look). Only what the photo shows counts: a head-and-
  // shoulders photo is matched on the top alone. Ours, a guide.
  const LOOK_LIMBS = [[[11, 13], [12, 14]], [[13, 15], [14, 16]], [[23, 25], [24, 26]], [[25, 27], [26, 28]]];   // (upper arms, forearms, thighs, shins)
  async function photoLook(ph) {
    const src = ph.src, W = src.width, H = src.height, img = src.getContext("2d").getImageData(0, 0, W, H).data;
    const seg = await segModel(), res = await seg.segment(src), mk = res?.categoryMask;
    let cls, mw, mh;
    try { if (!mk) throw new Error("the photo model found nothing"); mw = mk.width; mh = mk.height; cls = mk.getAsUint8Array().slice(); }
    finally { mk?.close?.(); res?.close?.(); }
    const kind = (x, y) => x < 0 || y < 0 || x >= W || y >= H ? -1 : cls[Math.min(mh - 1, Math.floor(y * mh / H)) * mw + Math.min(mw - 1, Math.floor(x * mw / W))];
    // (the person whose face this photo Sim has)
    const pm = await photoPoseOnce(), fb = ph.faces?.[ph.pick || 0]?.box, fx = fb ? (fb[0] + fb[2]) / 2 : 0.5, fy = fb ? (fb[1] + fb[3]) / 2 : 0.3;
    const P = ((await pm.detect(src)).landmarks || []).map(L => [L, Math.hypot(L[0].x - fx, L[0].y - fy)]).sort((a, b) => a[1] - b[1])[0]?.[0] || null;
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
    return {body: q.every(Boolean), top: mean(cloth), low: mean(low) || mean(shin), cover, at: whereWorn(P, pt, kind, W, H), cloth: whatWorn(pt, kind, (x, y) => { const o = 4 * (Math.floor(y) * W + Math.floor(x)); return [img[o], img[o + 1], img[o + 2]]; })};
  }
  // (P1) the person from their collar to the floor, for comparing their clothes' shape: {box: [x0, y0, x1, y1], feet: whether the photo shows them all
  // the way down}, or null without their shoulders and hips. Without their feet it's as tall as those say (measured on the game's plain figure).
  function whereWorn(P, pt, kind, W, H) {
    const mid = (...ks) => { const ps = ks.map(pt).filter(Boolean); return ps.length ? ps.reduce((t, p) => t + p[1], 0) / ps.length : null; };
    const sh = mid(11, 12), hip = mid(23, 24), foot = Math.max(...[27, 28, 29, 30, 31, 32].map(k => pt(k)?.[1] ?? -1));
    if (sh === null || hip === null || hip - sh < 0.03 * H) return null;
    const feet = foot > hip + 0.9 * (hip - sh), tall = feet ? (foot - sh) / 0.93 : (hip - sh) / 0.31, y0 = Math.max(0, sh - 0.07 * tall), y1 = feet ? Math.min(H, y0 + 1.02 * tall) : y0 + tall;
    const xs = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28].map(k => P[k]).filter(p => p && (p.visibility ?? 1) > 0.3).map(p => p.x * W);
    let x0 = Math.min(...xs), x1 = Math.max(...xs);
    const from = x0 - 0.15 * tall, to = x1 + 0.15 * tall;   // (a skirt or a coat is wider than the limbs in it)
    for (let y = y0; y < Math.min(H, y1); y += tall / 60) for (let x = from; x <= to; x += tall / 60) if (kind(x, y) === 4) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); }
    return {box: [Math.max(0, x0 - 0.03 * tall), y0, Math.min(W, x1 + 0.03 * tall), y1], feet};
  }
  // (P1) the colours of what they wear, a sample of each part of them that shows, however they stand: {top, low, feet: [[r, g, b], ...]}. The body
  // and arms, the legs, and round the feet (a shoe is often read as something they carry)
  function whatWorn(pt, kind, rgb) {
    const out = {top: [], low: [], feet: []}, put = (z, x, y, more) => { const k = kind(x, y); if (k === 4 || more && k === 5) out[z].push(rgb(x, y)); };
    const [ls, rs, lh, rh] = [11, 12, 23, 24].map(pt), wide = ls && rs ? Math.hypot(ls[0] - rs[0], ls[1] - rs[1]) : 0;
    if (wide) for (let v = 0.06; v < 1; v += 0.07) for (let u = 0.06; u < 1; u += 0.08) {
      const down = lh && rh ? null : v * 0.8 * wide, a = [ls[0] + (rs[0] - ls[0]) * u, ls[1] + (rs[1] - ls[1]) * u];   // (without their hips: just below the shoulders)
      if (down !== null) put("top", a[0], a[1] + down); else { const b = [lh[0] + (rh[0] - lh[0]) * u, lh[1] + (rh[1] - lh[1]) * u]; put("top", a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v); }
    }
    const along = (z, i, j, from, to, thick) => {
      const a = pt(i), b = pt(j); if (!a || !b) return;
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / L, ny = (b[0] - a[0]) / L;
      for (let t = from; t <= to; t += 0.04) for (const s of [-1, 0, 1]) put(z, a[0] + (b[0] - a[0]) * t + nx * s * thick * L, a[1] + (b[1] - a[1]) * t + ny * s * thick * L);
    };
    for (const [i, j] of [[11, 13], [12, 14], [13, 15], [14, 16]]) along("top", i, j, 0.15, 0.86, 0.08);
    for (const [i, j] of [[23, 25], [24, 26]]) along("low", i, j, 0, 0.95, 0.12);
    for (const [i, j] of [[25, 27], [26, 28]]) along("low", i, j, 0.1, 0.8, 0.08);
    for (const [knee, ankle, heel, toe] of [[25, 27, 29, 31], [26, 28, 30, 32]]) {
      const k = pt(knee), a = pt(ankle), foot = [heel, toe].map(pt).filter(Boolean);
      if (!k || !a || !foot.length) continue;
      const r = 0.12 * Math.hypot(a[0] - k[0], a[1] - k[1]), ends = [a, ...foot];
      for (const p of ends) for (const dx of [-r, 0, r]) for (const dy of [-r, 0, r]) put("feet", (p[0] + foot[0][0]) / 2 + dx, (p[1] + foot[0][1]) / 2 + dy, true);
    }
    return out;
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
  // (bodyOnly, D2: null unless the photo shows them from the shoulders to the hips)
  // shape (P1): by their shape with the colour left out (clothes_match.js), where the picture-matching model is here
  async function closestOutfits(ph, say, q = "", bodyOnly = false, shape = false) {   // (q, Phase 4b 2c: "&trial=1", only the outfits being tried on)
    const me = await photoLook(ph);
    if (bodyOnly && !(me.body && me.top)) return null;
    if (!me.top && me.cover.every(c => c < 0)) throw new Error("their clothes couldn't be seen clearly in the photo");
    const read = async (more, done) => {
      const all = [];
      let from = 0, total = 1;
      while (from < total) {
        const got = await api(`/api/studio/photo/outfits.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(ph.age || "Adult")}&sex=${ph.spec.sex}&from=${from}&n=25${more}`);
        if (got?.error) throw new Error(got.error);
        wearLabels(got);
        total = got.total || 0; from += 25; all.push(...(got.items || []));
        done(Math.min(from, total) / Math.max(1, total));
        if (!(got.items || []).length) break;
      }
      return all.filter(x => x[3]);
    };
    // (637) with their legs in the photo, the closest bottom too: a top is then compared as it would be worn, with it
    const legs = !!me.low || me.cover[2] >= 0 || me.cover[3] >= 0, withLow = legs && !q && (PH.lookLow ?? true);
    const lows = withLow ? await read("&part=bottom", v => say?.(Math.round(30 * v))) : [];
    const mine = {top: null, low: me.low, cover: [-1, -1, me.cover[2], me.cover[3]]};
    const low = lows.filter(x => !/\bapron\b/i.test(x[1])).map(x => [x, lookScore(mine, x[3])]).sort((a, b) => b[1] - a[1])[0]?.[0] || null;
    const all = await read(q, v => say?.(Math.round(withLow ? 30 + 70 * v : 100 * v)));
    const byShape = shape ? await outfitsByShape(ph, me, all, lows, say) : null;
    if (byShape) return byShape;
    const worn = (look, part) => part === 4 && low ? {top: look.top, low: low[3].low, cover: [look.cover[0], look.cover[1], low[3].cover[2], low[3].cover[3]]} : look;
    return all.map(([k, nm, f, look, part]) => [k, nm, f, lookScore(me, worn(look, part)), part, part === 4 && low ? {key: low[0], name: low[1]} : null]).sort((a, b) => b[3] - a[3]);
  }
  // clothes found for them put on: a top keeps the bottom the player chose, a full outfit takes its place (803). low
  // (637): the bottom found with it, {key, name}, worn unless they've chosen one; one found before gives way to it
  const LOW_FOUND = new WeakMap();
  // (1369) which photo Sims wear a bottom that was found, kept in this browser by their ID: a scene or a file made by this version still reads in an older one
  const lowKeep = (id, sp) => { const all = {...(store.get("phLow", {}) || {})}; delete all[id]; if (sp.bottom && LOW_FOUND.get(sp) === sp.bottom) all[id] = sp.bottom; store.set("phLow", Object.fromEntries(Object.entries(all).slice(-200))); };
  const lowSeed = (id, sp) => { if (id && sp?.bottom && store.get("phLow", {})?.[id] === sp.bottom) LOW_FOUND.set(sp, sp.bottom); };
  function wearFound(sp, key, name, part, low = null) {
    sp.outfit = key; sp.oname = String(name).slice(0, 120);
    if (part !== 4 || (low && sp.bottom && LOW_FOUND.get(sp) === sp.bottom)) { delete sp.bottom; delete sp.bname; }
    if (part === 4 && low && !sp.bottom) { sp.bottom = low.key; sp.bname = String(low.name).slice(0, 120); LOW_FOUND.set(sp, low.key); }
  }
  // the hairstyles a Sim of this sex can wear, best first: [[key, name, file, score 0-1, colours], ...] (say: how far,
  // 0-100). One a style: its colours (the same outline) are grouped, as [[key, name, file], ...]
  const HAIR_FRINGE = 1, HAIR_SIDE = 1, HAIR_CROWN = 1, HAIR_TOL = 0;
  const HAIR_TURN_SIGN = 1;   // (13 Dec 2026: which way the server turns a hairstyle for drawHead's turn; checked on drawn Sims)   // (Phase 2, 2.4: see closestHair; set from the hair exam's tuning half)
  // which of a style's colours to show, [[key, name, file, colour, stamp, its own hair colour or ""], ...] with the game's own first: the custom
  // colour chosen for them (own) if it comes in it, else their hair colour, by its hairtone first (Phase 2). One in a colour of its own counts as
  // the game's nearest, after those in the game's (2203: a black-haired Sim was given a caramel one)
  function hairIn(list, colour, own = "") {
    const named = new RegExp(`(?:_|[^a-z])${colour}${colour === "blond" ? "e?" : ""}$`, "i"), plain = list.filter(x => !x[5]);
    return (own && list.find(x => x[5] === own)) || plain.find(x => x[3] === colour) || plain.find(x => !x[3] && named.test(x[1])) || list.find(x => x[3] === colour) || plain[0] || list[0];
  }
  const hairWant = ph => /^Elder/.test(ph.hairAge || ph.age || "") ? "grey" : ph.spec.hair;   // (an elder's is always grey)
  // closestHair's list, in the order it's offered. out: [[key, name, file, score, [[key, name, file, colour, stamp, own colour, can't go in], ...]], ...]
  function hairsInOrder(out, want, own = "") {
    // the styles that come in their hair colour first (2203; a custom colour that's only nearest to it isn't it: brown hair got caramel), and the
    // game's own where two score the same (1283); the last three say how
    // they were scored (2217), whether it can't go in, and whether it's one for a bare head. (2272) Before all that, those that can go into the game
    // (a kimono wig was their first choice, and they went in wearing another): a bald one keeps its place, as nothing that can is bald.
    // (2399) First of all, those for a head the photo shows bare on top (x[5], bareStyle)
    const has = x => Math.max(...x[4].map(c => c[5] ? c[5] === own ? 2 : 0 : c[3] === want || !c[3] ? 1 : 0));
    const cant = x => x[4].every(c => c[6]), last = x => +(cant(x) && !/bald/i.test(x[1]));
    return out.sort((a, b) => (b[5] || 0) - (a[5] || 0) || last(a) - last(b) || has(b) - has(a) || b[3] - a[3] || !!a[2] - !!b[2]).map(x => { const [k, nm, f] = hairIn(x[4], want, own); return [k, nm, f, x[3], x[4], PH.hairByLook, cant(x), x[5] || 0]; });
  }
  // (2399) Judged by outline, a bald head can't match: the game's bald styles have no hair to lay over the photo's, so they score nothing, and any big style that
  // touched a few stray hairs came first (an Afro, for a man nearly bald on top). So where the photo clearly shows a bare top and no style fits well, a bald one comes first:
  // the semi-bald one with hair seen at the sides, else the bare one. Clearly: nearly all of the top is skin, and as colourful as the forehead, since the segmenter calls white
  // hair skin too (a black and white photo can't tell them apart, so it's left alone). Set on openly licensed photos of men; studio/README.md has the numbers.
  const BARE_SKIN = 0.8, BARE_HAIR = 0.03, BARE_TINT = 0.6, BARE_LEAST_TINT = 0.12, BARE_SIDES = 0.06, BARE_FIT = 0.36;
  function bareTop(ours, map, best) {
    const G = HAIR_GRID, L = map.L;
    if (best >= BARE_FIT || !ours.skin || ![10, 152, 105, 334, 234, 454].every(k => L?.[k])) return "";
    const c = v => v * G / PH_SIZE, top = c(L[10][1]), face = c(L[152][1]) - top, brow = c((L[105][1] + L[334][1]) / 2);
    const xl = c(Math.min(L[234][0], L[454][0])), xr = c(Math.max(L[234][0], L[454][0])), w = xr - xl, mid = (xl + xr) / 2;
    const cells = (x0, x1, y0, y1) => { const r = []; for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) if (x + 0.5 > x0 && x + 0.5 < x1 && y + 0.5 > y0 && y + 0.5 < y1) r.push(y * G + x); return r; };
    const share = (r, of) => r.length ? r.filter(i => of[i]).length / r.length : 0;
    const crown = cells(mid - 0.3 * w, mid + 0.3 * w, top - 0.26 * face, top - 0.06 * face), seen = share(crown, ours.known);
    if (seen < 0.6 || share(crown, ours.skin) < BARE_SKIN * seen || share(crown, ours.hair) > BARE_HAIR) return "";
    const tint = r => { const m = [0, 1, 2].map(n => r.map(i => ours.tint[3 * i + n]).sort((a, b) => a - b)[r.length >> 1] || 0), hi = Math.max(...m); return hi ? (hi - Math.min(...m)) / hi : 0; };
    const own = tint(cells(mid - 0.25 * w, mid + 0.25 * w, top + 0.02 * face, brow - 0.03 * face).filter(i => ours.skin[i]));
    if (own < BARE_LEAST_TINT || tint(crown.filter(i => ours.skin[i])) < BARE_TINT * own) return "";
    const down = top + 0.55 * face, sides = [...cells(xl - 0.2 * w, xl + 0.06 * w, top - 0.1 * face, down), ...cells(xr - 0.06 * w, xr + 0.2 * w, top - 0.1 * face, down)];
    return share(sides, ours.hair) > BARE_SIDES ? "sides" : "all";
  }
  // (2399) which of the bald styles a name is, for bareTop's answer: 2 the one that fits it, 1 the other, 0 neither
  const bareStyle = (name, bare) => { const k = /semibald/i.test(name) ? "sides" : /hairbald_bare/i.test(name) ? "all" : ""; return bare && k ? 1 + (k === bare) : 0; };
  async function closestHair(ph, map, say, q = "") {   // (q, Phase 4b 2c: "&trial=1", only the hairstyles being tried on)
    const ours = await photoHair(ph.src, ph.L, map), G = HAIR_GRID, half = PH_SIZE / 2 / map.S;
    const box = [map.cx - half, map.cx + half, map.cy - half, map.cy + half].map(v => Math.round(v * 1e4) / 1e4).join(",");
    // (13 Dec 2026) a turned photo: the outlines' meshes run the other way across from drawHead's (the columns are
    // swapped below for that), which face on hardly matters as the box is nearly centred; turned, the box and the
    // head's middle are mirrored for the server too. Measured on drawn Sims: their own style 0.61 overlap, not 0.16.
    const mir = map.turn && map.flip > 0, sbox = mir ? [-(map.cx + half), -(map.cx - half), map.cy - half, map.cy + half].map(v => Math.round(v * 1e4) / 1e4).join(",") : box;
    const age = ph.hairAge || "Adult";   // (0.72c: the age whose head made the map, so its own hairstyles are compared in its own box)
    ph.hairMask = {ours, box, flip: map.flip, src: ph.src, age};   // (0.67, D3: for making the chosen style to the photo)
    {   // (13 Dec 2026: the outline kept with the Sim, one a turn; Phase 4b group 4: with the server's way round of it,
        // its box, turn and the head's middle, so a hairstyle can be made to it later: studio_server.hairstyle_move)
      const t = +(map.turn || 0).toFixed(3), list = (ph.lookHair || []).filter(x => x.turn !== t);
      const sh = new Uint8Array(G * G), sk = new Uint8Array(G * G);
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const i = y * G + x, j = y * G + (map.flip < 0 ? x : G - 1 - x);
        sk[j] = ours.known[i] ? 1 : 0; sh[j] = ours.known[i] && ours.hair[i] ? 1 : 0;
      }
      const st = map.turn ? +((PH.hairTurnSign ?? HAIR_TURN_SIGN) * map.turn).toFixed(3) : 0;
      const smid = map.turn ? [+((mir ? -1 : 1) * map.mid[0]).toFixed(4), +map.mid[1].toFixed(4)] : [0, 0];
      ph.lookHair = [...list, {turn: t, grid: packBits(ours.hair), fit: {hair: packBits(sh), known: packBits(sk), box: sbox.split(",").map(Number), turn: st, mid: smid}}];
    }
    const all = [];
    let from = 0, total = 1;
    while (from < total) {
      const got = await api(`/api/studio/photo/hairs.json?hood=${encodeURIComponent(S.scene.hood)}&age=${age}&sex=${ph.spec.sex}&box=${sbox}&from=${from}&n=40${map.turn ? `&turn=${((PH.hairTurnSign ?? HAIR_TURN_SIGN) * map.turn).toFixed(3)}&mid=${((mir ? -1 : 1) * map.mid[0]).toFixed(4)},${map.mid[1].toFixed(4)}` : ""}${PH.hairHead !== undefined ? `&head=${PH.hairHead ? 1 : 0}` : ""}${q}`);
      if (got?.error) throw new Error(got.error);
      wearLabels(got);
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
    for (const [key, name, file, b, colour, stamp, own, cant] of all.sort((x, y) => !!x[2] - !!y[2])) {   // (the game's own first; else as they came)
      if (!b) continue;
      const same = groups.get(b);   // (2203: by the outline alone, whichever file each colour is in, or one style took all five places)
      if (same) { same.push([key, name, file, colour || "", stamp || "", own || "", cant || 0]); continue; }
      const colours = [[key, name, file, colour || "", stamp || "", own || "", cant || 0]]; groups.set(b, colours);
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
    const bare = bareTop(ours, map, Math.max(0, ...out.map(x => x[3])));
    PH.hairByLook = false;
    if (PH.hairLook ?? HAIR_BY_LOOK) {   // (637: by their look, where the picture-matching model is here: hair_match.js)
      const look = await hairByLook(ph, map, out, say).catch(e => { console.warn("hairstyles by their look:", e); return null; });
      if (look) { PH.hairByLook = true; out.forEach((x, i) => { x[3] = look[i] > -1 ? look[i] : x[3] - 10; }); }   // (one not worked out yet comes after, by its outline)
    }
    if (!PH.hairByLook && out.some(x => bareStyle(x[1], bare) === 2)) out.forEach(x => { x[5] = bareStyle(x[1], bare); });   // (2399: by their look a bald one is found already; hair at the sides with no semi-bald style for them, as for women and teens, changes nothing)
    return hairsInOrder(out, hairWant(ph), ph.spec.hairg);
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
    // (2404: in the same order as from one photo; by score alone, a style that can't go into the game or doesn't come in their colour could be first)
    return hairsInOrder([...sum.values()].map(([x, total, n]) => [x[0], x[1], x[2], total / n, x[4], x[7]]), hairWant(ph), ph.spec.hairg).map(x => { x[5] = first[0][5]; return x; });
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
      const r = await lm.detect(h.cv), L = r.faceLandmarks?.[0];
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
    const h = await drawHead(got.face, PH_SIZE, {...base.opts, turn: [turn, 0]}), L = (await (await faceModelOnce()).detect(h.cv)).faceLandmarks?.[0];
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
