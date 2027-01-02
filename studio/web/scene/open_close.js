  // ---------------------------------------------------------------- open and close
  async function open(opts = {}) {
    if (!data) return;
    if (opts.madeLot) {   // (Phase 6) from the Lot maker: the lot being made, as the scene's set
      const {madeLot, ...rest} = opts;
      await open(rest);
      if (S.open && S.scene && madeLot && typeof madeLot === "object") await useLot({made: madeLot, name: String(madeLot.name || "").slice(0, 120) || "A made lot", where: "front", turn: 0});
      return;
    }
    if (opts.videos) {   // (1.07) Studio's Videos: Scene underneath, the video editor over it
      // (8.37, item 36) the editor first, at once and with its own Close; Scene opens quietly behind it (it draws the
      // clips from Scene), with no "Your last scene" over the editor
      const {videos, ...rest} = opts, back = document.activeElement;
      try { await veLoad(); } catch (e) { return toast(couldnt("open the video editor", e.message), true); }
      const ve = window.StudioVideos.open(typeof videos === "string" ? {id: videos} : {});
      S.quiet = true;
      try { await open(rest); } finally { S.quiet = false; }
      if (S.returnTo?.closest?.("#studioVideos")) S.returnTo = back;   // (closing Studio goes back to where Videos was opened from)
      if (S.open && window.StudioVideos.isOpen) { window.StudioVideos.place(); window.StudioVideos.focus(); }
      return ve;
    }
    closePanel(true);
    const first = !S.open;
    if (first && !S.quiet) S.backTo = opts.maker && opts.back && !window.Studio?.inWindow ? opts.back : "";   // (2391: the page its window was opened from, to go back to)
    // (audit of 8.47, item 46) opened only for a photo Sim or a song: its window alone, without the last scene read
    // and drawn first. The last scene stays as it was kept, and comes back when Scene itself is asked for
    if (opts.maker && first && !S.scene) {
      S.onlyMaker = true; S.quiet = true;
      try { await open({}); } finally { S.quiet = false; }
      return;
    }
    if (S.onlyMaker && !opts.maker && !S.quiet) { S.onlyMaker = false; if (S.scene && !S.scene.sims.length && !S.scene.items.length) S.scene = null; }
    S.returnTo = first ? document.activeElement : S.returnTo;
    S.open = true;
    S.lotList = null;   // (the lots read again each visit: one saved in the game meanwhile is listed)
    if (!PH.sims) photoSims().catch(() => {});   // (My photo Sims, for Add a Sim)
    S.tool = store.get("scTool", "move");
    if (first) {
      shell(); wire();
      window.addEventListener("keydown", outside, true);
      window.addEventListener("resize", onResize);
      window.addEventListener("pointerup", ptrLost); window.addEventListener("pointercancel", ptrLost);
      S.timer = setInterval(() => autosave(), AUTOSAVE_MS);
      S.frontTimer = setInterval(checkFront, FRONT_MS);
    }
    if ((opts.scene || opts.guids?.length) && !S.scene) {
      // (0.45) nothing in memory (a Studio window just opened): the last scene as it was left, so starting another
      // still offers "Back to the last one" instead of quietly overwriting it
      try { const last = await api("/api/studio/autosave"); if (last?.scene && S.open) { S.scene = last.scene; S.id = last.id || ""; } else if (last?.error) S.keepLast = true; } catch { S.keepLast = true; }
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
      if (!got?.scene) toast(couldnt("open that picture's scene", got?.error || "it isn't saved any more"), true);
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
      // (Phase 5, P4) from the family tree: set out as Add a household's families are (tallest at the back), or a
      // legacy's heirs in a row, founder first
      if (S.open && (opts.layout === "family" || opts.layout === "row") && S.scene.sims.length > 1) {
        S.sel = S.scene.sims.map((r, i) => !r.photo && !r.kid ? "s" + i : "").filter(Boolean);
        await arrange(opts.layout);
        S.sel = []; render(); fit();
      }
      if (S.open) sideAndTop();
      if (prev) toast("Started a new scene.", false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
      return;
    }
    // (8.38) opened with a Sim, a household or their lot chosen in the tracker: an empty scene starts with them; one
    // with something in it stays as it was, with a button to start one with them
    const near = !S.quiet && opts.near?.guids?.length ? opts.near : null, away = () => near && (near.now || near.guids.some(g => !S.scene.sims.some(r => r.guid === g)));   // (near.now: a new scene asked for, from Today)
    const offer = () => near.now ? startWith(near) : toast("Your last scene, as you left it.", false, 10000, {action: {label: `New scene with ${near.name}`, run: () => startWith(near)}});
    if (S.scene?.hood === current) {   // (back to the one open before)
      shell(); S.viewKey = ""; await freshen(); await refresh();
      if (S.open && away()) return S.scene.sims.length || S.scene.items.length || S.scene.lot || S.scene.room ? offer() : startWith(near);
      return;
    }
    if (S.onlyMaker && S.quiet) { await openDoc(blank(), "", true); return; }   // (true: the last scene's kept copy left alone)
    // the last scene, as it was left (kept every few seconds, so it survives a crash too)
    let last = null;
    try { last = await api("/api/studio/autosave"); } catch {}
    if (!S.open) return;
    if (last?.error) toast(last.error, true);
    if (last?.scene && last.scene.hood === current && (last.scene.sims.length || last.scene.items.length)) {
      if (await openDoc(last.scene)) { S.dirty = true; if (away()) await offer(); else if (!S.quiet) toast("Your last scene, as you left it.", false, 10000, {action: {label: "New scene", run: () => newScene()}}); }   // (8.37, item 25)
    } else {
      await openDoc(blank(), "", true);
      // (Part 9) the last scene is another neighbourhood's: said, with a way back, before a new one takes its place
      const other = last?.scene?.hood && last.scene.hood !== current && (last.scene.sims?.length || last.scene.items?.length) && hoods.find(x => x.id === last.scene.hood);
      if (near && S.open) await startWith(near);
      else if (other && S.open && !S.quiet) toast(`Your last scene is in ${other.name}.`, false, 0, {action: {label: "Open it", run: async () => { if (await openDoc(last.scene)) S.keepLast = false; }}});
      // (phase 3.3) a new scene while the game plays a household here starts with them, on their lot
      else if (S.open && !S.quiet) { const hh = await playedHousehold(); if (hh && S.open && !S.scene.sims.length) await bringPlayed(hh); }
    }
    liveReading(); LV.asking?.then(() => { if (S.open) sideAndTop(); });   // (phase 3.3: what the game is doing, under Light)
  }
  // (8.38) a new scene with who was chosen in the tracker, on their lot when that was chosen on the map
  async function startWith(near) {
    if (near.lot == null) return open({guids: near.guids});
    const prev = S.scene && (S.scene.sims.length || S.scene.items.length) ? {doc: sceneDoc(), id: S.id} : null;
    if (!await openDoc(blank())) return;
    await bringPlayed({name: near.name, guids: near.guids.filter(g => sceneAble(whoOf(g))), lot: near.lot, lotName: String(near.lotName || ""), selected: null});
    if (prev && S.open) toast("Started a new scene.", false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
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
      if (a.sk) a.pending = {q: a.sk.q.map(x => x.slice()), t: a.sk.t.map(x => x.slice()), ...(a.sk.shut ? {shut: true} : {})};
      a.sim = sim; a.stage = null; a.sk = null; a.read = ""; a.err = "";
    }
  }
  function forMaker(what) {
    if (!S.open) return;
    if (what === "photo") photoDialog();
    else if (what === "new") newSim();   // (N1)
    else if (what === "copy") copySimDialog(S.scene.hood);   // (N2)
    else if (what?.copy) copyFrom(what.copy.hood, what.copy.guid, what.copy.name);
    else if (what?.photo) {   // (Phase 5, P20) a photo Sim from the Photo Sims page: its window, at Put in the game if asked
      photoSims(true).then(l => {
        const ps = l.find(x => x.id === what.photo);
        if (!ps) return toast("Couldn't open that Sim: it isn't there any more.", true);
        PH.goGame = !!what.game;   // (8.35: taken there once In the game is drawn, not after a guessed 400 ms)
        photoDialog(ps);
      }).catch(er => toast(couldnt("open that Sim", er), true));
    }
  }
  async function close() {
    if (S.open && STORY.shots.length) toast(STORY.shots.length === 1 ? "The story page's shot wasn't saved." : `The story page's ${STORY.shots.length} shots weren't saved.`);   // (8.35)
    STORY.shots = []; STORY.title = "";   // (0.36: the story page's shots last while Scene is open)
    if (S.kidPairs === false) S.kidPairs = null;   // (0.37: the interaction lists asked for again next time)
    if (!S.open) return;
    stopPlay(); soundStop(); mvStopAll(); faceModelClose(); MV.found = null;
    S.capDraft = null; S.err = "";   // (plan 252: a message about this visit doesn't wait for the next)
    if (S.refVideo) { URL.revokeObjectURL(S.refVideo.url); S.refVideo = null; }
    S.open = false;
    HOODS.clear();   // (other neighbourhoods' Sims fetched again next time: their newest saves)
    const saved = autosave(true);   // (the scene stays in memory; the window goes now)
    clearInterval(S.timer); clearInterval(S.frontTimer); S.gameFront = false;
    window.removeEventListener("keydown", outside, true);
    window.removeEventListener("resize", onResize);
    window.removeEventListener("pointerup", ptrLost); window.removeEventListener("pointercancel", ptrLost);
    S.view?.close(); S.view = null; S.viewKey = ""; S.viewSize = "";
    $("#studioScene")?.remove();
    document.body.classList.remove("studio-scene-open");
    dispatchEvent(new Event("studio-scene-closed"));   // (1408: the Photo Sims page reads its list again)
    if (S.returnTo?.isConnected) S.returnTo.focus(); else $("#main")?.focus({preventScroll: true});
    if (window.Studio?.closed && !S.elsewhere) Promise.resolve(saved).finally(() => window.Studio.closed());   // (0.45: Studio's own window goes with Scene, once its copy is kept)
    S.elsewhere = false;
  }
  // (audit of 8.47, item 5) for leaving.js: what isn't kept by itself, and the scene's copy kept now (false if it couldn't be)
  const unsaved = () => {
    const ph = PH.open, n = STORY.shots.length;
    return [...(photoLeft() ? [ph.id ? `Your latest changes to ${ph.spec.name || "the Sim you've made"}` : "A new Sim that hasn't been saved yet"] : []),
            ...(n ? [n === 1 ? "The story page's shot" : `The story page's ${n} shots`] : [])];
  };
  const keepNow = async () => { await autosave(true); return !S.autoFail; };
  window.StudioScene = {toneOther, toneAskFor, solidGuess, solidSlide, solidWanted, solidOffer, beardWorn, lensGuess, lensFind, lensChange, lensFrame, lensAt, lensTurn, lensSlide, earCuts, earColour, earringsLike, earringsNearest, set photoEarringsByLook(v) { PH.earringsByLook = v; }, beardLooks, beardRead, gameBeard, beardRgb, beardMadeRgb, beardHtml, beardGreyed, leavePhoto, set photoBeardLeast(v) { PH.beardLeast = v; }, unsaved, keepNow, get photoOpen() { return PH.open; }, moveOff, showDoing, workersAgain: () => mpAside.bad?.clear(), set photoFlat(v) { PH.flat = v; }, set photoPointsFor(v) { PH.pointsFor = v; }, set photoBrowPick(v) { PH.browPick = v; }, browPatch, photoBrow, get photoRounds() { return PH.rounds; }, set photoRounds(v) { PH.rounds = v; }, set photoGain(v) { PH.gain = v; }, set photoTries(v) { PH.tries = v; }, set photoLimit(v) { PH.limit = v; }, set photoSearchHold(v) { PH.searchHold = v; }, set photoSearchSig(v) { PH.searchSig = v; }, set photoTemplates(v) { PH.templates = v; }, set photoSmile(v) { PH.smile = v; }, set photoEyeSpan(v) { PH.eyeSpan = v; }, set photoAvgOverride(v) { PH.avgOverride = v; }, set photoSeed(v) { PH.seed = v; }, set photoExpr(v) { PH.expr = v; }, set photoRefine(v) { PH.refine = v; }, set photoLmFit(v) { PH.lmFit = v; }, set photoLmRidge(v) { PH.lmRidge = v; }, set photoLmReg(v) { PH.lmReg = v; }, set photoPointRounds(v) { PH.pointRounds = v; }, set photoPointGain(v) { PH.pointGain = v; }, set photoLmAim(v) { PH.lmAim = v; }, set photoAimGain(v) { PH.aimGain = v; }, set photoDistinct(v) { PH.distinct = v; }, set photoGrownOnly(v) { PH.grownOnly = v; }, set photoYoungOverride(v) { PH.youngOverride = v; }, get photoGrownPoints() { return PH.grownPoints; }, set photoWeak(v) { PH.weak = v; }, set photoHairLook(v) { PH.hairLook = v; }, set photoHairNew(v) { PH.hairNew = v; }, get photoHairByLook() { return PH.hairByLook; }, get photoHairNeeds() { return PH.hairNeeds; }, set photoHairNeeds(v) { PH.hairNeeds = v; }, hairModelHtml, hairLooks, hairLookOf, hairPack, hairUnpack, hairIn, closestHairAged: async (cv, L, sex, hair, keep, age) => closestHair(Object.assign(keep || {}, {src: cv, L, spec: {sex, hair}, hairAge: age}), await headMap(sex, age)), set photoCarry(v) { PH.carry = v; }, set photoStyleGain(v) { PH.styleGain = v; }, set photoFewTop(v) { PH.fewTop = v; }, set photoFewPush(v) { PH.fewPush = v; }, set photoFewKeep(v) { PH.fewKeep = v; }, set photoSimsStyle(v) { PH.simsStyle = v; }, set photoStyleLimit(v) { PH.styleLimit = v; }, set photoBestRound(v) { PH.bestRound = v; }, set photoGameColours(v) { PH.gameColours = v; }, set photoGameSkin(v) { PH.gameSkin = v; }, set photoAreaSkin(v) { PH.areaSkin = v; }, set photoAreaEyes(v) { PH.areaEyes = v; }, set photoCustomSkinMinL(v) { PH.customSkinMinL = v; }, set photoMoreW(v) { PH.moreW = v; }, set photoDepthW(v) { PH.depthW = v; }, set photoYawSign(v) { PH.yawSign = v; }, set photoMoreExpr(v) { PH.moreExpr = v; }, set photoHairMid(v) { PH.hairMid = v; }, set photoHairMidLo(v) { PH.hairMidLo = v; }, set photoHairMidHi(v) { PH.hairMidHi = v; }, set photoHairMidTable(v) { GAME_HAIR_LAB_MID = v; }, set photoRefMode(v) { PH.refMode = v; }, set photoColourLead(v) { PH.colourLead = v; }, set photoSexW(v) { PH.sexW = v; }, set photoLook(v) { PH.look = v; }, wholeGuess, set photoSexGuess(v) { PH.sexGuess = v; }, guessSex, set photoHairTurnSign(v) { PH.hairTurnSign = v; }, get photoViews() { return PH.views; }, set photoMakeupSuggest(v) { PH.makeupSuggest = v; }, set photoBeardSuggest(v) { PH.beardSuggest = v; }, set photoCustomSuggest(v) { PH.customSuggest = v; }, lookModel, set photoGlassesSuggest(v) { PH.glassesSuggest = v; }, set photoGlassesLook(v) { PH.glassesLook = v; }, drawHead, headMap, accTable, glassesFrom, glassesCut, glassesLike, glassesNearest, frameColour, sigEmbedRaw: cv => sigEmbed(cv, null, null), set photoAccOn(v) { PH.accOn = v; }, get photoStats() { return PH.stats; }, get photoFit() { return PH.open?.spec?.fit ? {...PH.open.spec.fit} : null; }, get photoStyle() { return PH.open?.spec?.style || ""; }, get photoSpec() { return PH.open?.spec ? JSON.parse(JSON.stringify(PH.open.spec)) : null; }, set photoScore(v) { PH.score = v; }, get photoTries() { return PH.tries; }, faceFeatures, faceAlike, closeDialog: () => closeDialog(), photoColours, makeupColours, lipColour, beardColour, customLoad, makeupTable, suggestLipstick, suggestBeard, glassesReading, glassesKind, glassesFrom, accTable, segModel, beardList: BEARDS, open, close, get state() { return S; }, get sound() { return SND; }, get lastFrames() { return MV.frames; }, get copying() { return MV; }, oneEuro, camTrackAt, cameraFrom, jointLabels, get motionReports() { return MOTION_REPORTS; }, captureBench, bodyPoints, sharpestCuts, sameBefore, cutsToTheFrame, whoIsWho, sanePose, faceFrom, faceMoveModel, gameFace, gameHands, findCuts, cutsFrom, greyOf, framesDecoded, capture: CAPTURE, backgroundMoves, lotSceneDialog, copyDialog, musicVideo, addAndSit, cameraPose, poseRest, balanceHint, playMove, holdMove, setSetting, soundDialog, speakerOf, motionDialog, photoDialog, wardrobeDialog, headMap, handMarkAt, underEyeRead, underEyeMarks, lay, sliderLabel, faceModel, drawHead, motionFrom, moved, follow, cleanTrack, poseModel, sceneDoc, step, addSims, addItem, openDoc, heldRig, smoothFix, undoFlips, fixMetrics, loopFind, loopMade, loopGap, fixAdvice, fixWords, fixFigures, fixChoices, detailWith, movedOne, findFaces, blank, suspectFrames, gameDance, gameDanceStop, gdSeedKey, liveParts: {gameStateOf, skyStateOf, weatherNow, gdSkill, tiredFace, gameLights, gameSky, lightUp, playedHousehold, set live(v) { LV.got = v; LV.at = performance.now(); }, fadeReset() { GS.at = GSK.at = 0; GS.seen = GSK.seen = null; }}, gameDanceClip: (i, name, mirror) => gdClip(S.actors[i], name, mirror),
    wornWith, wardrobePanel, lookScore, set photoAutoWear(v) { PH.autoWear = v; },   // (O1, D1, D2)
    skinMarks, marksOnHead, set photoMarkSet(v) { PH.markSet = v; }, set photoMarksFind(v) { PH.marksFind = v; }, set photoMarksOn(v) { PH.marksOn = v; }, set photoHairFringe(v) { PH.hairFringe = v; }, set photoHairSide(v) { PH.hairSide = v; }, set photoHairCrown(v) { PH.hairCrown = v; }, set photoHairTol(v) { PH.hairTol = v; }, set photoLookW(v) { PH.lookW = v; }, set photoLookLow(v) { PH.lookLow = v; }, set photoLookLab(v) { PH.lookLab = v; },   // (Phase 2, 2.5: the skin marks exam)
    closestOutfits: (src, faces, sex, age = "Adult", say, shape = false) => closestOutfits({src, faces, pick: 0, age, spec: {sex}}, say, "", false, shape),
    photoLook: (src, faces) => photoLook({src, faces, pick: 0}), shapeOfPhoto, shapeLookOf, shapeLooks, shapesOf, shapeId, shapeStem, clothColours, tintsFor, tintHalves, tintOpen, eyeAndCheekColours, makeupTable, set photoShapeNew(v) { PH.shapeNew = v; }, get photoShapeNeeds() { return PH.shapeNeeds; },   // (P1: clothes by their shape)   // (Phase 2, 2.4: the clothes exam)
    closestHair: async (cv, L, sex, hair, say, keep) => closestHair(Object.assign(keep || {}, {src: cv, L, spec: {sex, hair}}), await headMap(sex), say),
    // (13 Dec 2026) the same with a turned picture (turn, as drawHead's) and the picture face on beside it (more: [{cv, L,
    // yaw}], each searched at its own turn and the scores averaged)
    closestHairTurned: async (cv, L, sex, hair, turn, say) => closestHair({src: cv, L, spec: {sex, hair}}, await headMapAt(sex, "Adult", turn), say),
    hairsInOrder, bareTop, bareStyle,
    closestHairAll: async (cv, L, sex, hair, more, say) => closestHairAll({src: cv, L, spec: {sex, hair}}, more.map(m => ({...m, src: m.cv, kind: "side"})), await headMap(sex), say),   // (0.67, D1: the bench's hairstyle exam; keep: an object given the photo's hair, for hairShape)
    set photoHairHead(v) { PH.hairHead = v; },
    set photoGreyHair(v) { PH.greyHair = v; }, photoRedo: id => PH.redo(id),
    poseFrom, picGrid, dropSit, seatUnder, offSeat, holdArms, waysOf, lookPoint, doList, doThis, stopPlay, makeLoop, gameDance, playPair, feetUp, startIn, makeRoom, roomBy, doorways, setModel, seatPlace, unseat, tableNear, standsIn,   // (E1 to E11: their checks)
    hairReading: {guessSex, sigEmbed, hairLooksReady},   // (29 Dec 2026: hair from a photo, makerhair.js)
    forMaker,   // (Photo Sims and Make for the game: a photo Sim's window)
    // (0.75) what the music video maker (musicvideo.js) works with
    kit: {S, M, deg, blinkSeed, lipTrack, mouthTo, compose, fxOn, MOTION_FPS, MOTION_MAX, CAPTURE, act, simRec, isPet, shown, drawnItems, lights, lightUp, backdropOf, heldFollow, ghostOfActor, cam, tl, showAt, posed, express, draw, stopPlay, holdMove,
          camUsual, seekTo, boxOf, hipOf, colourOf, photoPoseOnce, faceModelOnce, faceModelClose, faceFeatures, leftOut, ortModel, bodyFeatures, secondLook, facingCheck, turnRound, detailPass, stillCamera, clearOnes, clearly, asNumbered, whereabouts, sameOnes, MV, whileDown, nameAfter, segModel, hardToSee, easePins, onFloor, legsSeen, reportLine, wardWait, madeBy, accTable, accGameSay, wornForSay, keptOffSay, accOffSay, palmFromHand, headFromFace, helperTracks, sureOf, mp4File, boxBytes, sendVideo,
          dialog, closeDialog, field, hintMore, busy, lc, spaceFor, sceneTitle, sideAndTop, findCuts, onBeat, naturalHands, gameHands, GAME_HANDS, danceLib, danceLibFrom, gameMoves, MATCH, pairMoves, closeTogether, copyTogether,
          // (1.07) and the video editor (videoedit.js, videomake.js)
          veLoad, camAt, lensDraw, lotView, photosAgain, hiddenTubs, bedTub, bedOpened, raiseSel, change, take, put, dragStart, dragEnd, moveBy, offSeat, addAndSit, newClear, pieceBox, lotWide: () => !!lotInfo(), ghostAt, playTimeline, soundsReady, soundUrl, audioCtx, isKid, sceneDoc, openDoc, held, refresh: () => render(), place,
          songDialog, radioSongs, keepSound}};   // (Phase 5, P9: a music video's song onto the radio; the radio's songs in Music)
})();
