  // ---------------------------------------------------------------- what the controls do
  function wireCanvas(cv) {
    // (8.37) a press stays a click until the pointer has gone a few pixels (more for a finger or pen): only then does
    // it move the selection or turn the view, so a wobble while clicking moves nothing and adds no step of Undo
    let drag = null, how = "", moved = false, downAt = null, from = null, slop = 4, press = null, tapRef = "", boxFrom = null, ctxAt = null;
    const touches = new Map();
    let was2 = null;
    const pinch = () => { const [a, b] = [...touches.values()]; return {mid: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1}; };
    cv.style.touchAction = "none";
    for (const x of [cv, $("#scCtx")]) if (x) x.oncontextmenu = e => e.preventDefault();
    cv.onpointerdown = e => {
      try { cv.setPointerCapture(e.pointerId); } catch {}
      cv.focus({preventScroll: true});
      ctxClose(); tapRef = ""; boxFrom = null; ctxAt = null;
      if (e.pointerType === "touch") {
        touches.set(e.pointerId, [e.clientX, e.clientY]);
        if (touches.size === 2) { drag = null; was2 = pinch(); return; }
        if (touches.size > 2) return;
      }
      drag = from = [e.clientX, e.clientY]; downAt = [e.offsetX, e.offsetY]; moved = false; press = null; slop = e.pointerType === "mouse" || !e.pointerType ? 4 : 9;
      // (8.37, item 46) right- or middle-drag slides the view (a right-click without moving opens the menu); Shift means
      // finer and Ctrl adds to the selection, nothing else; one finger on a touch screen always turns the view
      if (e.button === 2 && S.tool === "move") ctxAt = [e.offsetX, e.offsetY];
      how = e.button === 1 || e.button === 2 ? "pan" : S.tool === "look" || S.tool === "pose" ? "look" : "pick";
      if (how === "pick" && e.pointerType === "touch") { how = "look"; tapRef = S.view ? hitAt(e.offsetX, e.offsetY) : ""; return; }
      if (how === "pick" && S.view) {   // Select and move: what's under the pointer is picked; dragging moves the selection
        const ref = hitAt(e.offsetX, e.offsetY), add = e.ctrlKey || e.metaKey || e.shiftKey;
        if (add && !ref) { how = "box"; boxFrom = [e.offsetX, e.offsetY]; return; }   // (Ctrl+drag on empty floor: a box round what to select)
        if (add) { S.sel = S.sel.includes(ref) ? S.sel.filter(r => r !== ref) : [...S.sel, ref]; S.lotSel = null; how = "none"; sideAndTop(); redraw(); return; }
        if (ref && !S.sel.includes(ref)) { S.sel = [ref]; S.lotSel = null; sideAndTop(); redraw(); }
        if (!ref) { how = "look"; return; }   // empty floor: look round (a click without moving clears the selection)
        press = [...new Set([...selSims().map(x => "s" + x), ...(selItems().length ? ["items"] : []), ...(selItems().length ? S.scene.sims.map((r, x) => r.seat ? "s" + x : null).filter(Boolean) : [])])];
        how = "press";   // (the move starts once the pointer has gone past the slop)
      }
    };
    // (8.37) the move itself: refused, with why, when everything selected is locked
    const grab = parts => {
      const recs = [...selSims().map(i => simRec(i)), ...selItems().map(k => S.scene.items[k])].filter(Boolean);
      if (recs.length && recs.every(r => r.locked)) {
        toast(`Locked: unlock ${recs.length > 1 || selSims().length ? "them" : "it"} under In the scene to move ${recs.length > 1 || selSims().length ? "them" : "it"}.`);
        return false;
      }
      return dragStart(parts, "ptr");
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
      if (!moved) {
        if (Math.hypot(e.clientX - from[0], e.clientY - from[1]) < slop) return;
        moved = true;
        if (how === "press") { how = grab(press) ? "move" : "none"; if (how === "move") floorDragStart(downAt[0], downAt[1]); }
        if (how === "pan") ctxAt = null;
      }
      if (how === "box") { boxShow(boxFrom, [e.offsetX, e.offsetY]); return; }
      const dx = e.clientX - drag[0], dy = e.clientY - drag[1]; drag = [e.clientX, e.clientY];
      if (how === "pan") panBy(dx, dy);
      else if (how === "look") viewTo(cam().yaw + dx * 0.008, cam().pitch + dy * 0.3);
      else if (how === "move" && dragStep?.kind === "ptr") { if (!floorDragTo(e.offsetX, e.offsetY, e.altKey)) moveSel(dx, dy, cv); }   // (8.37: not after Esc has put the drag back; item 44: the floor stays under the pointer)
      else return;
      redraw();
    };
    cv.onpointerup = cv.onpointercancel = e => {
      touches.delete(e.pointerId);
      if (touches.size < 2) was2 = null;
      if (how === "move") { floorDrag = null; if (dragStep?.kind === "ptr" && (e.type === "pointercancel" || !dropSit(e.altKey, e.offsetX, e.offsetY))) dragEnd(); }
      else if (how === "box") { boxShow(null); if (moved) boxSelect(boxFrom, [e.offsetX, e.offsetY]); boxFrom = null; }
      else if (how === "pan" && !moved && ctxAt) ctxOpen(ctxAt[0], ctxAt[1]);
      else if (how === "look" && !moved && e.pointerType === "touch" && S.tool === "move") { S.sel = tapRef ? [tapRef] : []; S.lotSel = null; sideAndTop(); redraw(); }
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
    // (8.37) a sideways scroll doesn't zoom; the step follows how far it scrolled (a wheel's click about 10%, a
    // trackpad's many small scrolls a little each; Ctrl+wheel is a trackpad pinch), never more than 10% at once
    cv.onwheel = e => {
      e.preventDefault();
      if (Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;
      const px = e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 600 : 1), k = e.ctrlKey ? 0.01 : 0.001;
      zoomBy(Math.exp(Math.max(-0.1, Math.min(0.1, -px * k))), e.offsetX, e.offsetY); redraw();
    };
    cv.ondblclick = e => {
      if (!S.view) return;
      const ref = hitAt(e.offsetX, e.offsetY), i = ref[0] === "s" ? +ref.slice(1) : -1, a = i >= 0 && act(i), hip = a && worldOf(a, a.sk.at.pelvis !== undefined ? "pelvis" : "root_trans");
      if (hip) { lookAt(hip); redraw(); return; }
      const k = ref[0] === "i" ? +ref.slice(1) : -1;
      if (k >= 0) { lookAt(S.view.placed(midOf(S.items[k]), S.items[k].slot)); redraw(); return; }
      // (8.37, item 45: a double-click on empty floor does nothing; the lot's Where moves the scene round it)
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
    for (const i of selSims()) { const r = simRec(i); if (r.locked) continue; r.place.x += mx; r.place.y += my; if (r.seat) unseat(i, true); }
    for (const k of selItems()) {
      const r = S.scene.items[k]; if (r.locked) continue;
      r.place.x += mx; r.place.y += my;
      S.scene.sims.forEach((s, i) => { if (s.seat?.item === k) seatPlace(i); });
    }
  }
  // (8.37) a Sim moved or turned off their seat stands up there, as choosing Not on furniture has them do (they kept
  // the seat's body pose, sitting on nothing); the drawing is fetched again once the drag or turn ends
  // (moved: dragged off a chair of the lot's own they go back to the scene's floor, as the floor there may not be the chair's)
  function unseat(i, moved = false) {
    const r = simRec(i), it = S.items[r.seat?.item];
    if (moved && it && /^lot_/.test(it.rec.model || "") && Math.abs((r.place.z || 0) - pieceUp(it)) < 0.002) putUp(r, it.rec.place.z);
    upFrom(r);
    r.seat = null; r.stance = ""; r.with = ""; act(i).pending = null;
    if (dragStep) dragStep.reload = true;
  }
  const redraw = () => { if (!S.playing) draw(); else place(); };

  function wire() {
    const el = $("#studioScene");
    el.addEventListener("keydown", keys);
    // (8.35) the Moves list plays on Play, Enter or a double-click, not on each step through it with the arrows
    const playChosen = () => {
      const m = $("#scMove");
      if (!m || m.disabled) return;
      if (!m.value) return toast("Choose a dance or move first.");
      return m.value.startsWith("ours:") ? chooseOurDance(selSims(), m.value.slice(5)) : playMove(selSims(), m.value);
    };
    el.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "scMove") { e.preventDefault(); playChosen(); } });
    el.addEventListener("dblclick", e => { if (e.target.closest?.("#scMove")) playChosen(); });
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
      if (mb) { S.menu = S.menu === mb.dataset.scMenu ? "" : mb.dataset.scMenu; sideAndTop(); const m = S.menu; if (m) requestAnimationFrame(() => S.menu === m && [...$(`#${m}`)?.nextElementSibling?.querySelectorAll("button:not([disabled]), select, input") || []].find(x => x.offsetWidth)?.focus({preventScroll: true})); return; }
      // (Part 7) in the In the scene list, Shift+click, Hide and Lock leave it open; picking one closes it
      const keepList = S.menu === "scListMenu" && t.closest("#scListMenuPop") && (t.closest("[data-sc-hide], [data-sc-lock]") || ((e.shiftKey || e.ctrlKey || e.metaKey) && t.closest("[data-sc-pick]")));
      if (S.menu && !keepList && !t.closest(".sc-menu-pop label, .sc-menu-pop select, .sc-menu-pop input, .sc-menu-pop summary")) {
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
        S.sel = e.shiftKey || e.ctrlKey || e.metaKey ? (S.sel.includes(ref) ? S.sel.filter(r => r !== ref) : [...S.sel, ref]) : [ref];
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
      const cx = t.closest("[data-sc-ctx]"); if (cx) return ctxDo(cx.dataset.scCtx);   // (E3: the menu's own lists)
      const sh = t.closest("[data-sc-sithere]"); if (sh) { const [i, w] = sh.dataset.scSithere.split("|"); return w[0] === "t" ? lotSit(+i, +w.slice(1)) : sitOn(+i, +w); }
      const ed = t.closest("[data-sc-edit]"); if (ed) return editDo(ed.dataset.scEdit);   // (8.37, item 45: the right-click menu)
      if (!t.closest("#scCtx")) ctxClose(); else if (t.closest("[data-sc-lock], [data-sc-hide]")) setTimeout(ctxClose);
      const sst = t.closest("[data-sc-setting]"); if (sst) return setSetting(sst.dataset.scSetting);   // (8.37, item 32)
      const pts = t.closest("[data-sc-points]");
      if (pts) { S.scene.points = pts.dataset.scPoints; return sideAndTop(); }
      const b0 = t.closest("button"), id = b0?.dataset.scDo || b0?.id;   // (data-sc-do: More's copies of the wide window's buttons)
      const acts = {
        scUndo: () => step(true), scRedo: () => step(false), scPhoto: pictureDialog, scSave: saveDialog, scSaveNew: () => saveDialog(true), scOpen: openDialog, scVideos: openVideos, scNewScene: newScene, scCopy: copyDialog, scGameSong: songDialog, scRecolour: () => maker(), scMts: mtsDialog, scMade: changesList, scKeys: keysCard, scClose: close,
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
        scLookEach: () => lookEachOther(), scPairHold: () => holdPair(), scPosePics: () => posePics(selSims()[0]), scHoldPlay: () => playMove(selSims(), holdPlayKey(simRec(selSims()[0]))), scSeatPlay: () => playMove(selSims(), "seat:" + simRec(selSims()[0])?.stance),
        scAllLook: async () => { const si = selSims(); await change(si.map(i => "s" + i), () => si.forEach(i => { simRec(i).look = "camera"; })); si.forEach(i => posed(act(i))); draw(); },
        scDress: async () => { const i = selSims()[0]; await change(["s" + i], async () => { const r = simRec(i); r.oseed = nextOutfit(r.oseed); if (r.wear) r.wear = r.wear.hair ? {hair: r.wear.hair, hname: r.wear.hname} : null; act(i).pending = null; await refresh(); }); sideAndTop(); },
        scOwnOutfit: async () => { const i = selSims()[0]; await change(["s" + i], async () => { const r = simRec(i); r.oseed = 0; if (r.wear) r.wear = r.wear.hair ? {hair: r.wear.hair, hname: r.wear.hname} : null; act(i).pending = null; await refresh(); }); sideAndTop(); },
        scRoom: () => roomDialog(),
        scLotsAgain: () => { lotList(true); right(); },
        scLotTake: () => lotTake(S.lotSel), scLotDrop: () => lotDrop(S.lotSel), scLotBack: () => lotBack(), scLotHome: () => lotHome(),
        scTCam: setCamKey, scTCamDrop: dropCamKey,
        scTCamTrackOff: async () => { await change(["bg"], () => { S.scene.camtrack = null; }); timeBar(); draw(); },
        scMoveHold: holdMove, scMovePlay: playChosen, scMoveStop: () => { if (S.playing?.gd) return gameDanceStop(); stopPlay(true); sideAndTop(); }, scMoveKeys: moveToKeys,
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
        scPhEdit: async () => { const r = simRec(selSims()[0]), ps = (await photoSims()).find(x => x.id === r?.photo); if (ps) photoDialog(ps); else toast("Couldn't open that Sim: it isn't there any more.", true); },
        scMvFix: () => fixDialog(selSims()[0]),
        scMvLoop: () => makeLoop(selSims()[0]),
        scMvOff: async () => { const i = selSims()[0]; MOTION_REPORTS.delete(simRec(i)?.guid || ""); await change(["s" + i], () => { simRec(i).motion = null; delete simRec(i).more; }); const a = act(i); if (a) { a.shown = null; posed(a); } draw(); sideAndTop(); },
        scSndOff: () => { hush(); setSound(selSims()[0], null); },
        scSndHear: () => { const s = simRec(selSims()[0])?.sound; if (s) hear(s.src, t.closest("button")); },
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
      if (t.dataset.scDress) return dressThing(selItems()[0], t.dataset.scDress, t.value);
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
      if (t.id === "scMove") return;   // (8.35: played on Play, Enter or a double-click)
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
      if (t.id === "scLotAt" || t.id === "scLotSpin" || t.id === "scLotStuff" || t.id === "scLotOn") {   // (Part 7: the lot's place, turn and things, after choosing it)
        const l = {...S.scene.lot};
        if (t.id === "scLotAt") { l.where = t.value; delete l.at; delete l.level; }
        if (t.id === "scLotSpin") l.turn = +t.value;
        if (t.id === "scLotStuff") l.things = t.checked;
        if (t.id === "scLotOn") l.on = t.checked || undefined;   // (8.47)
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
        await change(["s" + i], async () => { const r = simRec(i), a = act(i), to = t.value === "stand" ? "" : t.value;
          if (camPoseNow(a) && to === (r.stance || "") && !r.seat) { a.sk = M.skeleton(a.start); r.hands = ""; posed(a); }   // (528) out of a game pose, back to the way of standing it was laid over
          r.stance = to; r.with = ""; r.seat = null; act(i).pending = null; await refresh(); });
        draw(); return sideAndTop();
      }
      if (t.id === "scSeat" && t.value.startsWith("+add|")) return addAndSit(si[0], ...t.value.split("|").slice(1));
      if (t.id === "scSeat" && t.value.startsWith("+lot|")) return lotSit(si[0], +t.value.slice(5));
      if (t.id === "scWith") return t.value === "+" ? addDialog("sim") : withSim(si[0], +t.value);
      if (t.id === "scSeat") {
        const i = si[0];
        if (!t.value) return standUp(i);   // (2021: put at y 0, wherever that was: from a lot's hot tub, 12 m off and in the air)
        await change(["s" + i], async () => {
          const r = simRec(i);
          { const [k, pk, sl] = t.value.split("|"); r.seat = {item: +k, slot: +sl}; r.stance = pk; seatPlace(i, true); moveOff(i); }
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
      if (t.id === "scHoldWay" && t.value) return giveThing(si[0], heldOf(simRec(si[0]))?.item || "", "", t.value);
      if (t.id === "scHold" || t.id === "scHoldHand") {
        const h = heldOf(simRec(si[0]));
        return giveThing(si[0], t.id === "scHold" ? t.value : h?.item, t.id === "scHoldHand" ? t.value : "");
      }
      if (t.id === "scLook") return lookAtThing(si[0], t.value);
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
          const r = simRec(i); r.age = t.value; if (r.seat) offSeat(i); r.stance = ""; r.with = ""; act(i).pending = null;   // (1944: they stood on their seat)
          if (mate >= 0) { const m = simRec(mate); m.stance = ""; m.with = ""; act(mate).pending = null; }
          await refresh();
        });
        return sideAndTop();
      }
      if (t.id === "scOutfit") return wearFor(si[0], t.value);
      if (t.id === "scPoseUse" && t.value) {
        // (8.37) the list keeps the pose used, so the next arrow press goes on to the next pose, not back to the first
        const p2 = (savedPoses || []).find(x => x.id === t.value), a = act(si[0]);
        if (a) a.poseUsed = t.value;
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
      if (t.id === "scFaceWide") { setWide(t.checked); return sideAndTop(); }   // (N4)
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
        simRec(i).place.turn = +t.value * deg; if (simRec(i).seat) unseat(i); draw();
      } else if (t.id === "scItemTurn") {
        const k = selItems()[0];
        if (dragStep?.kind !== "item:" + k && !dragStart(["items", ...S.scene.sims.map((r, x) => r.seat ? "s" + x : null).filter(Boolean)], "item:" + k)) return sideAndTop();
        S.scene.items[k].place.turn = +t.value * deg; bedTub(k);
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
  // (plan 261) the video editor, over Scene as it is
  async function openVideos() {
    try { await veLoad(); } catch (e) { return toast(couldnt("open the video editor", e.message), true); }
    stopPlay();
    await window.StudioVideos.open({});
  }
  // (0.22) Add a Sim and Add a household from any neighbourhood: its Sims are fetched once when it's chosen
  const hoodPick = h => (typeof hoods !== "undefined" && hoods.length > 1)
    ? field("Neighbourhood", `<select id="scAddHood">${hoods.map(x => `<option value="${esc(x.id)}"${x.id === h ? " selected" : ""}>${esc(x.name)}${x.id === S.scene.hood ? " (this scene's)" : ""}</option>`).join("")}</select>`) : "";
  let addTok = 0;
  let addBoxCC = null;   // (the open Add box's way to take the Downloads furniture, and the game's, once they're read: Find and the focus stay)
  async function addDialog(kind, hood = store.get("scAddHood", "") || S.scene.hood, fromList = false) {
    if (typeof hoods === "undefined" || !hoods.some(x => x.id === hood)) hood = S.scene.hood;
    const tok = ++addTok;
    let d = hoodNow(hood);   // (the open neighbourhood, or one already fetched: the box opens at once)
    if (!d) try { d = await hoodData(hood); } catch (e) { store.set("scAddHood", ""); if (tok !== addTok || !S.open) return; toast(couldnt(`open ${hoodLabel(hood)}`, e.message || "it didn't answer"), true); hood = S.scene.hood; d = data; }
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
        // (8.37, item 28) a household arrives lined up as a family (tallest at the back), everyone selected and
        // Together's Arrange them open; a legacy line-up in a row
        const lineUp = async (gs, how) => {
          closeDialog();
          if (!await addSims(gs, hood)) return;   // (nobody added: the Sims already there stay where they were put)
          S.sel = gs.map(g => S.scene.sims.findIndex(r => sameSim(r, g, hood) && !r.age)).filter(i => i >= 0).map(i => "s" + i);
          if (S.sel.length > 1) {
            await arrange(how);
            const f = store.get("scFolds", {}); f.group = true; store.set("scFolds", f);
            S.rtab = "together"; S.tabSig = S.sel.join() + "|";
          }
          render(); fit(); sideAndTop();
        };
        box.querySelectorAll("[data-sc-fam]").forEach(b => b.onclick = () => lineUp(b.dataset.scFam.split(","), "family"));
        box.querySelectorAll("[data-sc-fam2]").forEach(b => b.onclick = () => lineUp(b.dataset.scFam2.split(","), "family"));
        box.querySelector("[data-sc-legacy]") && (box.querySelector("[data-sc-legacy]").onclick = () => lineUp(box.querySelector("[data-sc-legacy]").dataset.scLegacy.split(","), "row"));
      });
    }
    // (Part 7) one Add… for every kind of thing: Sims, photo Sims, pets and furniture in one list to search, each added
    // with one click; a household and a Sim from a photo from the buttons above it
    const able = d.sims.filter(f3dAble).sort((x, y) => (y.playable - x.playable) || fullName(x).localeCompare(fullName(y)));
    const inScene = new Set(S.scene.sims.filter(r => hoodOf(r) === hood).map(r => r.guid));
    const gone = d.sims.filter(x => x.dead && sceneAble(x)).sort((x, y) => fullName(x).localeCompare(fullName(y)));
    const pets = (d.pets || []).filter(sceneAble).sort((x, y) => x.first.localeCompare(y.first));
    const row = (attr, name, sub, off, pic = "") => `<li><button type="button" class="sc-addrow${pic ? " haspic" : ""}" ${attr}${off ? " disabled" : ""} data-find="${esc((name + " " + sub).toLowerCase())}">${pic}<b>${esc(name)}</b><small>${esc(sub)}${off ? " · in the scene" : ""}</small></button></li>`;
    // (plan 257) the furniture was below every Sim there is: what to list is chosen at the top, and stays so while Scene is open
    const KINDS = [["", "Everything"], ["sim", "Sims"], ["pet", "Pets"], ["thing", "Furniture"]];
    const kindOf = title => /^Furniture/.test(title) ? "thing" : title === "Pets" ? "pet" : "sim";
    const group = (title, rows, dot = "") => rows ? `<div class="sc-addgrp" data-kind="${kindOf(title)}"><h4>${dot ? `<span class="mk-dot" style="background:${dot}" aria-hidden="true"></span>` : ""}${title}</h4><ul class="sc-addlist">${rows}</ul></div>` : "";
    const sims = list => list.map(x => row(`data-sc-addsim="${x.guid}"`, fullName(x), x.age || "", inScene.has(x.guid), facePic(d, hood, x))).join("");
    const cc = ccPieces();
    const body = hoodPick(hood)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scAddFam">A household…</button><button type="button" class="btn small" id="scAddNew">New Sim…</button><button type="button" class="btn small" id="scAddPhoto">From a photo…</button><button type="button" class="btn small" id="scAddCopy">Copy a Sim…</button></div>`
      + `<label class="sc-field"><span class="sr">Find</span><input type="search" id="scAddFind" placeholder="Find a Sim, pet or piece of furniture" aria-label="Find a Sim, pet or piece of furniture"></label>`
      + `<div class="sc-seg sc-addkinds" role="group" aria-label="What to list">${KINDS.map(([k, t]) => `<button type="button" class="chip-btn" data-sc-kind="${k}">${t}</button>`).join("")}</div>`
      + `<div class="sc-addbox" id="scAddList">`
      + group("In your households", sims(able.filter(x => x.playable)))
      + group("Townies and other Sims", sims(able.filter(x => !x.playable)))
      + group("Sims who have died (as ghosts)", sims(gone))
      // (Phase 5, P20) each photo Sim can be shared from here too, without opening its photo window
      + group("Sims you've made", (PH.sims || []).map(x => row(`data-sc-addphoto="${x.id}"`, x.name, "Made Sim", S.scene.sims.some(r => r.guid === x.id))
          .replace("</li>", `<button type="button" class="btn small subtle sc-addshare" data-sc-sharephoto="${esc(x.id)}" title="One file to send to a friend with the tracker" aria-label="Share ${esc(x.name || "this Sim")}">Share…</button></li>`)).join(""))
      + group("Pets", pets.map(x => row(`data-sc-addsim="${x.guid}"`, x.first, x.species || "Pet", inScene.has(x.guid), facePic(d, hood, x))).join(""))
      + group("Furniture", furniture().map(([k, t]) => row(`data-sc-additem="${k}"`, t, "", false)).join("")
        + row(`data-sc-additem="+dining"`, "A dining set", "Table and four chairs", false)
        + SECTIONALS.map(([k, t]) => row(`data-sc-additem="+sectional-${k}"`, "A sectional sofa", t, false)).join(""))
      + `<div id="scAddCC">${group("Furniture from your Downloads", cc.map(p => row(`data-sc-additem="+cc-${p.id}"`, p.label, "", false)).join(""))}</div><div id="scAddPieces">${piecesHtml(group, row)}</div>`
      + `<p class="hint" id="scAddNone" hidden>Nothing here matches.</p></div>`;
    dialog("Add to the scene", body, box => {
      wireHood(box);
      box.querySelector("#scAddFam").onclick = () => addDialog("family", hood, true);
      box.querySelector("#scAddPhoto").onclick = () => photoDialog();
      box.querySelector("#scAddNew").onclick = () => newSim();   // (N1)
      box.querySelector("#scAddCopy").onclick = () => copySimDialog(hood);   // (N2)
      const find = box.querySelector("#scAddFind");
      find.oninput = () => {
        const q = find.value.trim().toLowerCase(), only = S.addKind || "";
        let any = false;
        box.querySelectorAll("[data-sc-kind]").forEach(b => { const on = b.dataset.scKind === only; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
        box.querySelectorAll(".sc-addgrp").forEach(g => {
          let n = 0;
          g.querySelectorAll(".sc-addrow").forEach(b => { const on = !q || b.dataset.find.includes(q) || g.querySelector("h4").textContent.toLowerCase().includes(q); b.parentElement.hidden = !on; if (on) n++; });
          g.hidden = !n || !!only && g.dataset.kind !== only; any ||= !g.hidden;
        });
        const none = box.querySelector("#scAddNone");
        none.hidden = any;
        none.innerHTML = `Nothing here matches.${only && q ? ` <button type="button" class="btn link small" id="scAddAll">Look in everything</button>` : ""}`;   // (528)
        none.querySelector("#scAddAll")?.addEventListener("click", () => { S.addKind = ""; find.oninput(); find.focus(); });
      };
      box.querySelectorAll("[data-sc-kind]").forEach(b => b.onclick = () => { S.addKind = b.dataset.scKind; find.oninput(); box.querySelector("#scAddList").scrollTop = 0; });
      find.oninput();
      box.querySelectorAll("[data-sc-addsim]").forEach(b => b.onclick = () => { closeDialog(); addSims([b.dataset.scAddsim], hood); });
      box.querySelectorAll("[data-sc-addphoto]").forEach(b => b.onclick = () => { closeDialog(); addPhoto(b.dataset.scAddphoto); });
      box.querySelectorAll("[data-sc-sharephoto]").forEach(b => b.onclick = () => { closeDialog(); Studio.share("photo", [b.dataset.scSharephoto]); });
      const wireItems = el => el.querySelectorAll("[data-sc-additem]").forEach(b => b.onclick = () => {
        const k = b.dataset.scAdditem; closeDialog();
        return k === "+dining" ? addDiningSet() : k.startsWith("+sectional-") ? addSectional(k.slice(11)) : k.startsWith("+piece-") ? addPiece(k.slice(7)) : k.startsWith("+cc-") ? addCC(k.slice(4)) : addItem(k);
      });
      wireItems(box);
      addBoxCC = () => {   // (only its own group drawn again, filtered by what's typed)
        const at = box.querySelector("#scAddCC"); if (!at || !box.isConnected) return;
        at.innerHTML = group("Furniture from your Downloads", (S.ccPieces || []).map(p => row(`data-sc-additem="+cc-${p.id}"`, p.label, "", false)).join(""));
        wireItems(at);
        const pieces = box.querySelector("#scAddPieces");
        if (!pieces.firstChild) { pieces.innerHTML = piecesHtml(group, row); wireItems(pieces); piecePics(box); }
        find.oninput();
      };
      if (S.pieces) piecePics(box); else loadPieces();
      requestAnimationFrame(() => find.isConnected && find.focus());
    });
  }

  function keysCard() {
    // (8.37, item 46) every key and the mouse, in groups; Shift always means finer and Ctrl adds to the selection
    const rows = [
      ["", "Everywhere"], ["Ctrl+Z", "Undo"], ["Ctrl+Y or Ctrl+Shift+Z", "Redo"], ["Ctrl+S", "Save scene"], ["V, P, L", "Select, Pose, Camera"],
      ["Esc", "Close a box or menu, then clear the selection. Twice more closes Scene"], ["?", "This list"],
      ["", "The mouse"], ["Click", "Select what's under the pointer"], ["Ctrl+click", "Add to or take from the selection"],
      ["Drag", "Move what's selected (Select), or look round from empty floor"], ["Ctrl+drag on empty floor", "Select everything inside a box"],
      ["Right-drag or middle-drag", "Slide the view"], ["Right-click, the menu key or Shift+F10", "A menu of what you can do here: sit, hold, look at, change outfit"], ["Wheel", "Zoom"],
      ["Drag a Sim onto a seat", "They sit down (Alt as you let go: they stand there)"], ["Alt while dragging", "Move freely, off the tiles of a lot or room"], ["Double-click", "Centre on a Sim or piece"],
      ["", "What's selected (Select)"], ["Arrow keys", "Nudge it (Shift: finer)"], ["R", "Turn it 45° (Shift: 5°)"],
      ["Page Up and Page Down", "Raise and lower it (Shift: finer)"], ["Ctrl+D", "Copy the furniture selected"], ["Ctrl+A", "Select everything"],
      ["Delete", "Remove what's selected from the scene"],
      ["", "The view (nothing selected)"], ["← and → or Q and E", "Turn the view"], ["↑ and ↓ or Page Up and Page Down", "Tilt the view"], ["W A S D", "Slide the view"],
      ["+ and −", "Zoom"], ["F", "Fit everyone in"], ["Home", "Back to the starting view"], ["Space", "Stop an interaction that's playing"],
      ["", "Posing"], ["Click the body (Pose)", "Choose the joint there: drag its rings, or the ball inside"],
      ["Arrow keys, [ and ]", "Turn the chosen joint (Shift: 1°); R puts it back"], ["Shift while dragging a ring or handle", "Finer"], ["Alt while dragging a ring", "Turn in 15° steps"],
      ["Page Up and Page Down (on the rings)", "The joint before or after it"], ["Q (on the rings)", "Rings in the joint's own or the screen's directions"],
      ["P (on a hand or foot)", "Pin it while you pose the rest"], ["Alt+drag or the wheel (on a hand or foot)", "Nearer or further away"],
      ["", "The timeline"], ["Click a pose's marker", "Go to it"], ["Drag a pose's marker, or the arrow keys on it", "Move it to another moment"],
      ["", "Touch screens"], ["One finger", "Turn the view; a tap selects"], ["Two fingers", "Slide and zoom the view"]];
    dialog("Keys and help", hintMore("Select a Sim or a piece in the picture or under In the scene, and the panel's tabs change it.",
        "Add Sims, pets and furniture with Add… at the top. The panel's tabs pose them, change their faces and looks, or make them dance; Save picture or video keeps either, and the scene's name, at the top left, has Save scene.")
      + `<table class="sc-keys"><tbody>${rows.map(([k, w]) => k ? `<tr><th scope="row"><kbd>${esc(k)}</kbd></th><td>${esc(w)}</td></tr>` : `<tr class="sc-keyhead"><th scope="colgroup" colspan="2">${esc(w)}</th></tr>`).join("")}</tbody></table>`
      + `<details class="sc-about"><summary>Studio's files</summary><div id="scDisk">${loadingHtml()}</div><p class="hint">What's new lists Studio's changes with the rest of the tracker's.</p></details>`, box => {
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
          // (8.37, item 51: none of these can be undone, so each asks first, saying what goes for good)
          const Q = {removed: ["Clear what you removed?", "Removed scenes, lots, drafts and videos go for good. They can't be put back."],
                     pictures: ["Clear unused pictures?", "Pictures no scene, Undo or kept picture uses go for good. They can't be put back."],
                     videos: ["Clear downloaded videos?", "Videos fetched for copying dances go for good and can't be put back. Copied moves stay."]}[what];
          if (Q && !await ask({title: Q[0], html: `<p>${Q[1]}</p>`, ok: "Clear for good", danger: true})) return;
          b.disabled = true;
          // (pictures: the scene as it is now is kept first, and anything the scene or its Undo names stays)
          let keep = [];
          if (what === "pictures") { await autosave(true); keep = [...new Set(JSON.stringify([S.scene, S.done, S.undone]).match(/[0-9a-f]{16}/g) || [])]; }
          try { const r = await api("/api/studio/clear", {what, keep}); disk(r.usage); if (what === "removedvideos") dispatchEvent(new Event("studio-removed-cleared")); toast(r.gone ? "Cleared" : "Nothing to clear"); }
          catch (e) { b.disabled = false; toast(couldnt("clear them", e.message), true); }
        });
      };
      box.querySelector(".sc-about").addEventListener("toggle", async () => {
        try {
          const r = await api("/api/studio/info");
          disk(r.usage);
        } catch (e) { box.querySelector("#scDisk").innerHTML = `<p class="hint">${esc(couldnt("add up Studio's files", e.message))}</p>`; }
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
      if (dragCancel()) return;   // (8.37: during a drag, Esc puts it back and does nothing else)
      if (typing && !dlg) { t.blur(); $("#scCv")?.focus({preventScroll: true}); return; }   // (0.74: Esc leaves a text box, as anywhere else; it doesn't close Scene)
      if (dlg) return closeAsked();   // (8.35: the photo window asks first if its Sim isn't saved)
      if (!$("#scCtx")?.hidden) { ctxClose(); $("#scCv")?.focus({preventScroll: true}); return; }   // (8.37: the right-click menu)
      if (S.menu) { const m = S.menu; S.menu = ""; sideAndTop(); $(`#${m}`)?.focus({preventScroll: true}); return; }
      if (S.joint && gizmoJoint()) { S.joint = ""; $("#scCv")?.focus({preventScroll: true}); return sideAndTop(); }
      if (S.sel.length) { S.sel = []; return sideAndTop(); }
      if (S.lotSel != null) { S.lotSel = null; lotMark(); return sideAndTop(); }   // (8.37: a thing on the lot lets go too)
      return Studio.escClose(e, $("#scClose"), "Scene");   // (8.40: nothing left to step back from: a second Esc closes it)
    }
    if (dlg) return;
    if ((e.ctrlKey || e.metaKey) && !typing) {
      if (k === "z" && !e.shiftKey) { e.preventDefault(); return step(true); }
      if (k === "y" || (k === "z" && e.shiftKey)) { e.preventDefault(); return step(false); }
      if (k === "s") { e.preventDefault(); return saveDialog(); }
      if (k === "d" && !inForm) { e.preventDefault(); return duplicateSel(); }   // (8.37, item 45)
      if (k === "a" && !inForm) { e.preventDefault(); return selectAll(); }
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey || inForm) return;
    if (t.closest?.("#scCtx") && ctxKey(e, t)) return;
    if (t.id === "scCv" && S.view && (e.key === "ContextMenu" || e.key === "F10" && e.shiftKey)) { e.preventDefault(); return ctxByKey(); }   // (1574)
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
    // (8.37, item 45) with something selected and the picture in focus, the arrows nudge it, R turns it and Page Up and
    // Page Down raise and lower it (Shift: finer); with nothing selected they move the view, as before
    if (t.id === "scCv" && S.tool === "move" && S.sel.length && !S.playing) {
      const arrow = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}[e.key];
      if (arrow) { e.preventDefault(); return nudge(arrow[0], arrow[1], e.shiftKey); }
      if (k === "r") { e.preventDefault(); return turnSel(e.shiftKey); }
      if (e.key === "PageUp" || e.key === "PageDown") { e.preventDefault(); return raiseSel(e.key === "PageUp", e.shiftKey); }
    }
    const stp = 40;
    // (8.37, item 52: the arrows turn and tilt the view, as in every 3D view; W A S D still slide it)
    const act2 = {ArrowLeft: () => viewTo(cam().yaw - 0.15), a: () => panBy(stp, 0), ArrowRight: () => viewTo(cam().yaw + 0.15), d: () => panBy(-stp, 0),
                  ArrowUp: () => viewTo(cam().yaw, cam().pitch - 5), w: () => panBy(0, stp), ArrowDown: () => viewTo(cam().yaw, cam().pitch + 5), s: () => panBy(0, -stp),
                  q: () => viewTo(cam().yaw - 0.15), e: () => viewTo(cam().yaw + 0.15), PageUp: () => viewTo(cam().yaw, cam().pitch - 5), PageDown: () => viewTo(cam().yaw, cam().pitch + 5),
                  "+": () => zoomBy(1.15), "=": () => zoomBy(1.15), "-": () => zoomBy(1 / 1.15), f: () => fit(), Home: resetView}[k];
    if (!act2) return;
    if (/^(Arrow|Page|Home)/.test(e.key) && t.id !== "scCv") return;   // (elsewhere they move round the buttons)
    e.preventDefault(); act2(); redraw();
  };
  // a key pressed with the focus outside Scene (on the page behind, or nowhere): handled as Scene's, never the page's
  const outside = e => {
    if (e.target.closest?.("dialog:modal")) return;   // (524: the guide, or any box of the browser's own, over Scene: its keys are its own)
    if (!S.open || $("#studioScene")?.contains(e.target) || e.target.closest?.("#toast, #studioMaker, #studioLots, #studioVideos, #ask")) return;   // (Make for the game and the Lot maker, over Scene, have their own keys)
    if ($("#studioLots, #studioMaker")) return;   // (8.37: with the Lot maker open over Scene, a key with the keyboard nowhere is the Lot maker's; plan 276: and Make for the game's)
    e.stopPropagation();
    if ($("#studioVideos:not([hidden])")) return;   // (8.40: nor does Scene hear one from behind them)
    if (e.key === "Tab") { e.preventDefault(); $("#scCv")?.focus(); return; }
    keys(e);
  };
  function trapTab(e) {
    const root = !$("#scDialog").hidden ? $("#scDialog") : $("#studioScene");
    // (Phase 5, a11y) only what can take focus: a control in a folded part passes offsetParent but not checkVisibility,
    // and with one of those last Tab never reached "the last" and left Scene
    const all = [...root.querySelectorAll("button, select, input, [tabindex='0'], summary, a[href]")]
      .filter(x => !x.disabled && x.tabIndex >= 0 && x.offsetParent !== null && (x.checkVisibility ? x.checkVisibility({visibilityProperty: true}) : true) && !x.closest("[inert], [hidden]"))
      // (one stop for a group of radio buttons, as the browser makes it: the chosen one, or the first)
      .filter((x, _, list) => x.type !== "radio" || !x.name || (x.checked || !list.some(y => y.type === "radio" && y.name === x.name && y.checked) && list.find(y => y.type === "radio" && y.name === x.name) === x));
    if (!all.length) return;
    // (Phase 7, a11y_check) Scene moves the focus itself on every Tab: left to the browser, a control the list above
    // doesn't count (a closed fold's contents, a colour box) let Tab out from what looked like the middle
    const i = all.indexOf(document.activeElement);
    e.preventDefault();
    all[i < 0 ? (e.shiftKey ? all.length - 1 : 0) : (i + (e.shiftKey ? all.length - 1 : 1)) % all.length].focus();
  }
  let resizeT = 0;
  // (8.37) not while a drag is under way: a new picture would take its canvas, and the drag's end with it
  const onResize = () => { clearTimeout(resizeT); resizeT = setTimeout(() => { if (ptrDrag()) onResize(); else if (S.open) render(); }, 200); };
  // (8.37) a drag whose canvas or handle went (drawn again) while the mouse was down still ends, as one step of Undo
  const ptrLost = () => { if (dragStep?.kind === "ptr") dragEnd(); };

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

