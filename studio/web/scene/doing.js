  // ---------------------------------------------------------------- acting on things directly (E1 to E7, E9)
  // A Sim sat on a seat from the picture (dropped on it, or its right-click menu's "Sit here"), the lot's own seats
  // too; the right-click menu's second lists (sit, hold, look at, outfit, with another Sim); a moment of an
  // interaction kept as each Sim's own pose; the game's loop of the way they're sitting.
  const SEAT_KEYS = {sofa: "sit", loveseat: "sit", armchair: "sit", diningchair: "dine", doublebed: "bed", singlebed: "bed", crib: "crib", hottub: "tub",
    easel: "easel", piano: "piano", drums: "drums", bike: "bike", treadmill: "treadmill", punchbag: "punchbag", telescope: "telescope", decks: "decks", pottery: "pottery", hammock: "hammock"};
  const SITS = new Set(["sit", "dine", "bed", "crib", "tub"]);   // (E8: the rest are pieces to do something at, in the Do list)
  const OFF_FEET = new Set([...SITS, "hammock", "piano", "drums", "bike", "pottery"]);   // (1532: seated or lying at these too; at an easel they stand)
  const LIES = new Set(["bed", "crib", "hammock"]);
  const theThing = s => { const t = String(s || "piece"); return "the " + (/^[A-Z]{2}/.test(t) ? t : t[0].toLowerCase() + t.slice(1)); };
  const waysOf = a => [...(isKid(a) ? [] : a?.stage?.object_poses || []), ...usesOf(a)];
  // the way they'd use a kind of seat: the one they have now if it suits, else the first their age has
  function wayOn(i, use) {
    const a = act(i), r = simRec(i), ways = waysOf(a).filter(p => p[2] === use && !ALONG.has(p[0]));
    return !use ? "" : (r.seat && S.items[r.seat.item]?.use === use && ways.some(p => p[0] === r.stance) ? r.stance : ways[0]?.[0]) || "";
  }
  const sitAble = i => { const a = act(i); return !!a?.stage && !isPet(a) && !a.busy && !simRec(i).locked; };
  // a piece's free seats as [slot, x, y] in the scene; a Sim lying along a sofa takes every seat on it
  function freeSeats(i, k) {
    const it = S.items[k], p = it?.rec.place;
    if (!it?.stage || it.rec.hidden) return [];
    const t = p.turn || 0, c = Math.cos(t), sn = Math.sin(t), on = S.scene.sims.filter((x, j) => j !== i && x.seat?.item === k);
    if (on.some(x => ALONG.has(x.stance))) return [];
    return it.slots.map((sl, n) => [n, p.x + c * sl[0] - sn * sl[1], p.y + sn * sl[0] + c * sl[1]]).filter(([n]) => !on.some(x => x.seat.slot === n));
  }
  // the free seat on piece k nearest a point (where the Sim stands, unless given): {item, slot, pk, far}, or null
  function seatOn(i, k, at = null) {
    const pk = wayOn(i, S.items[k]?.use), p = at || [simRec(i).place.x, simRec(i).place.y];
    if (!pk) return null;
    const [best] = freeSeats(i, k).map(([n, x, y]) => ({item: k, slot: n, pk, far: Math.hypot(x - p[0], y - p[1])})).sort((x, y) => x.far - y.far);
    return best || null;
  }
  const whyNoSeat = (i, k) => wayOn(i, S.items[k]?.use) ? `There's no free seat on ${theThing(S.items[k].label)}.` : `${who(i)} can't use ${theThing(S.items[k]?.label)}.`;
  function sitIn(i, s) {
    const r = simRec(i);
    r.seat = {item: s.item, slot: s.slot}; r.stance = s.pk; r.with = ""; act(i).pending = null;
    seatPlace(i, true); moveOff(i);
  }
  async function sitOn(i, k, at = null) {
    if (!sitAble(i)) return;
    const s = seatOn(i, k, at);
    if (!s) return toast(whyNoSeat(i, k));
    await change(["s" + i], async () => { sitIn(i, s); await refresh(); });
    S.sel = ["s" + i]; draw(); sideAndTop();
  }
  // where a seat's Sim was let go of: standing in the piece or as good as on one of its seats, or with the pointer on
  // its cushions
  function seatUnder(i, px, py) {
    const p = simRec(i).place, over = px === undefined ? null : planeAt(px, py, (p.z || 0) + 0.5);
    let best = null;
    S.items.forEach((it, k) => {
      const q = it.rec.place, t = -(q.turn || 0), c = Math.cos(t), sn = Math.sin(t), b = box3Of(it.stage);
      const inside = at => { const dx = at[0] - q.x, dy = at[1] - q.y, x = c * dx - sn * dy, y = sn * dx + c * dy; return !!b && x > b[0] && x < b[3] && y > b[1] && y < b[4]; };
      const on = !!over && inside(over), s = seatOn(i, k, on ? over : null);
      if (s && SITS.has(it.use) && (on || s.far < 0.3 || inside([p.x, p.y])) && (!best || s.far < best.far)) best = s;
    });
    return best;
  }
  // a drag of one Sim let go of over a seat: they sit there, all in the drag's own step of Undo (Alt leaves them be)
  function dropSit(free, px, py) {
    const d = dragStep, si = selSims(), i = si[0];
    if (free || d?.kind !== "ptr" || si.length !== 1 || selItems().length || !sitAble(i) || S.playing) return false;
    const s = seatUnder(i, px, py);
    if (!s) return false;
    dragStep = null;
    sitDropped(d, i, s);
    return true;
  }
  async function sitDropped(d, i, s) {
    S.held = true;
    try { sitIn(i, s); await refresh(); } finally { S.held = false; }
    if (!S.open || d.doc !== S.docN) return;
    S.done.push({parts: d.parts, before: d.before, after: d.parts.map(take), at: Date.now()}); if (S.done.length > UNDO_MAX) S.done.shift();
    S.undone = []; S.dirty = true;
    sideAndTop(); tableCheck();
    if (!store.get("scSatTold", false)) { store.set("scSatTold", true); toast("Dropped on a seat, a Sim sits down. Hold Alt as you let go to stand them there."); }
  }
  // (E6) the seats on the lot itself, nearest a point first: [n, label, use, how far, how much higher]; not those above the storey shown
  function lotSeats(i, near = null) {
    const l = S.scene.lot, top = lotView()?.top ?? 1e9;
    if (!l || S.room?.slot === undefined) return [];
    const c = Math.cos(l.turn || 0), s = Math.sin(l.turn || 0), p = near || [simRec(i).place.x, simRec(i).place.y], z = simRec(i)?.place.z || 0;
    return (S.room.stage?.things || []).filter(t => SEAT_KEYS[t[2]] && t[6] <= top && t[6] > -1.5 && wayOn(i, SEAT_KEYS[t[2]]))
      .map(t => [t[0], t[3], SEAT_KEYS[t[2]], Math.hypot(c * t[4] - s * t[5] - p[0], s * t[4] + c * t[5] - p[1]), t[6] - z]).sort((x, y) => x[3] - y[3]);
  }
  // the view slid to a Sim who's out of it now
  function bringIn(i, edge = 30) {
    const a = act(i), cv = $("#scCv"), at = cv && a.slot !== undefined ? S.view?.project([0, 0, 0.8], a.slot) : null;
    if (at && at.depth > 0 && at.x > edge && at.y > 30 && at.x < cv.clientWidth - edge && at.y < cv.clientHeight - 30) return;
    const p = simRec(i).place;
    cam().pan = [p.x, p.y];
  }
  // (1573) who's just been put to something, in view: an easel or a piano was between them and the camera, or they'd gone to another room.
  // On a lot clearWay turns for them, past the walls too; with none, the first way round (then from higher up) that no piece is in
  function showDoing(i) {
    const a = act(i);
    if (!S.view || a?.slot === undefined || simRec(i).hidden) return;
    draw(); bringIn(i, 120);
    if (lotInfo()) {
      clearWay([a], [30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180]);
      if (wayNote) frontOver();
      return;
    }
    const {yaw, pitch} = cam(), items = shownItems().filter(it => it.slot !== undefined).map(it => [it, lotSolid(it.stage)]);
    const clear = () => {
      draw();
      const k = S.view.camera, ct = Math.cos(k.tilt), O = [k.cx + k.px + k.dist * ct * Math.sin(k.yaw), k.py + k.dist * ct * Math.cos(k.yaw), k.cz - k.dist * Math.sin(k.tilt)];
      return ["head", "spine2"].map(b => worldOf(a, b)).filter(Boolean).every(p => {
        const far = 1 - 0.1 / Math.hypot(...M.sub(p, O));
        return !items.some(([it, parts]) => {
          const q = it.rec.place, c = Math.cos(q.turn || 0), s = Math.sin(q.turn || 0), into = w => { const x = w[0] - q.x, y = w[1] - q.y; return [c * x + s * y, -s * x + c * y, w[2] - (q.z || 0)]; };
          const o = into(O), d = M.sub(into(p), o);
          return parts.some(([, v]) => { for (let n = 0; n < v.length; n += 9) { const t = triAt(o, d, v, n); if (t !== null && t > 0 && t < far) return true; } return false; });
        });
      });
    };
    if (clear()) return;
    for (const down of [Math.max(pitch, 0), 25, 45]) for (const turn of [30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180]) {
      viewTo(yaw + turn * deg, down);
      if (clear()) return;
    }
    viewTo(yaw, pitch); draw();
  }
  // Front, and over the top of a chair or a table that hides them from it (1405); as Front is where no height shows them
  function frontOver() {
    for (const down of [0, 20, 35, 50]) { viewOf("front", down); if (!wayNote) return; }
    viewOf("front");
  }
  async function lotSit(i, n, pk = "", then = null) {
    const t = lotThing(n);
    if (!t || !sitAble(i)) return;
    const was = {...simRec(i).place};
    let ok = false;
    const did = await change(["items", "bg", "s" + i], async () => {
      const it = await lotPiece(n);
      if (!it) return;
      const s = seatOn(i, S.items.indexOf(it));
      if (s) { sitIn(i, pk ? {...s, pk} : s); ok = true; }
      await refresh();
      if (ok && then) await then();
    });
    S.lotSel = null; S.sel = ["s" + i];
    // (1405) a seat across the house is seen from its front, past any wall: they could be behind one, with nothing said
    if (ok) { const p = simRec(i).place; if (S.view && act(i)?.slot !== undefined && Math.hypot(p.x - was.x, p.y - was.y) > 1.5) frontOver(); else bringIn(i); }
    if (did && !ok && !S.err) toast(`${who(i)} can't use ${theThing(t[3])}.`);
    draw(); sideAndTop();
  }

  // ---------------------------------------------------------------- what they hold and look at
  const waysToHold = item => S.heldList?.find(x => x[0] === item)?.[3] || [];   // [[way, its label, the side it's for]]
  // (E2) how the game has a Sim hold it: their arms and the thing itself, by age and sex; kept while Scene is open
  const HOLDS = new Map();
  const holdKey = (a, item, hand, way) => String(new URLSearchParams({item, way, hand, age: a.rec.age || (a.sim?.age === "Young Adult" ? "Adult" : a.sim?.age || "Adult"), sex: sexOf(a)}));
  async function holdGot(a, item, hand, way) {
    const k = holdKey(a, item, hand, way);
    if (!HOLDS.has(k)) { let r = null; try { r = await api(`/api/studio/held.json?${k}`); } catch { return null; } HOLDS.set(k, r?.q ? r : null); }
    return HOLDS.get(k);
  }
  // the arms as the game has them for it, onto a Sim's pose (the other hand: mirrored); how: false puts back what a
  // thing let go of had set, wherever it hasn't been posed by hand since
  function holdArms(a, got, hand, on) {
    const from = got.side, flip = from !== "b" && hand !== from, c = M.copySk(a.sk), names = Object.keys(got.q).filter(n => a.sk.at[n] !== undefined);
    for (const n of names) c.q[c.at[n]] = got.q[n].slice();
    if (flip) M.mirror(c, a.start0, from, ARM);
    for (const n of flip ? ARM.map(b => hand + "_" + b) : names) {
      const k = a.sk.at[n];
      if (k === undefined) continue;
      if (on) { if (Math.abs(M.dot4(a.sk.q[k], c.q[k])) < 0.9999) (a.armsWas ??= new Map()).set(k, a.sk.q[k].slice()); a.sk.q[k] = c.q[k]; }   // (1362: how they were is kept, for when it's let go)
      else if (Math.abs(M.dot4(a.sk.q[k], c.q[k])) > 0.9999) a.sk.q[k] = (a.armsWas?.get(k) || a.start0.q[k]).slice();
    }
  }
  // what a Sim holds, still held as they take a new pose (once it's been asked for: heldFor in scene/sims.js does)
  function holdStill(a) {
    const h = heldOf(a.rec), got = h?.way && HOLDS.get(holdKey(a, h.item, h.hand, h.way));
    if (got) holdArms(a, got, h.hand, true);
  }
  // (1401) a frame of the way they're sitting, with their arms as the thing they hold has them
  function holdFrame(a, bones) {
    const h = heldOf(a.rec), got = h?.way && HOLDS.get(holdKey(a, h.item, h.hand, h.way));
    if (!got || !a.sk || !a.start0) return bones;
    const sk = poseFrom(a.sk, bones);
    holdArms({sk, start0: a.start0}, got, h.hand, true);
    const out = bones.slice();
    M.world(sk).forEach((w, i) => { const n = sk.num[i]; if (n >= 0 && out[n]) out[n] = {q: w.q, t: w.t}; });
    return out;
  }
  const OWN_WAY = "own";   // (1362: held with the arms as they're posed, as before 8.89; kept in a scene as no way at all)
  async function giveThing(i, item, handTo = "", wayTo = "", stand = false) {   // (stand: on their feet for it, E8)
    const a = act(i), h = heldOf(simRec(i));
    if (!a?.sk) return;
    if (item) await heldList();
    const own = wayTo === OWN_WAY || !wayTo && h?.item === item && !h.way;   // (and the other hand chosen for it leaves the arms be)
    const ways = waysToHold(item), way = own ? null : ways.find(w => w[0] === (wayTo || (h?.item === item ? h.way : ""))) || ways[0];
    const hand = way?.[2] === "b" ? "r" : handTo || (h?.item === item && h.hand) || (way?.[2] || S.heldList?.find(x => x[0] === item)?.[2]?.replace("b", "r") || "r");
    if (!await change(["s" + i], async () => {
      if (stand && (simRec(i).seat || /^(o|u|c|b)-/.test(simRec(i).stance || ""))) { if (simRec(i).seat) offSeat(i); else { simRec(i).stance = ""; simRec(i).with = ""; a.pending = null; } await refresh(); }
      const r = simRec(i), was = h?.way ? await holdGot(a, h.item, h.hand, h.way) : null, got = item && way ? await holdGot(a, item, hand, way[0]) : null;
      if (act(i) !== a || !a.sk) return false;
      a.pins = null;
      if (was) holdArms(a, was, h.hand, false);
      if (h) handShape(a, r.hands || "", [h.hand]);   // (the hand let go of: as the Hands choice has it)
      r.hold = item ? `${item}|${hand}${got ? "|" + way[0] : ""}` : "";
      if (!item && r.look === "held") r.look = "";
      if (got) { holdArms(a, got, hand, true); if (/^(ear|look|read|play|sing)$/.test(way[0]) && r.look) r.look = ""; }   // (their head is where the thing needs it)
      if (item && !got?.pieces?.length) handShape(a, "fist", [hand]);
    })) return;
    posed(a); await refresh(); sideAndTop();
  }
  // Look at: the camera, another Sim (their ID), a piece in the scene ("i<n>"), a thing on the lot ("t<n>"), or what
  // they're holding ("held")
  async function lookAtThing(i, v) {
    await change(["s" + i], () => { simRec(i).look = v; });
    posed(act(i)); draw(); sideAndTop();
  }
  async function lookEachOther() {
    const [i, j] = selSims();
    if (j === undefined) return;
    await change(["s" + i, "s" + j], () => { simRec(i).look = simRec(j).guid; simRec(j).look = simRec(i).guid; });
    for (const x of [i, j]) posed(act(x));
    draw(); sideAndTop();
  }
  function lookPoint(a) {   // where a piece, a thing on the lot or the thing in their hand is, in the scene; null if it isn't there
    const v = a.rec.look || "";
    if (v === "held") {
      const h = heldOf(a.rec), k = h && a.sk?.at[h.hand + "_hand"];
      return k === undefined || k === null || a.slot === undefined ? null : S.view.placed(M.world(a.sk)[k].t, a.slot);
    }
    if (v[0] === "t") { const t = lotThing(+v.slice(1)); return t && S.room?.slot !== undefined ? S.view.placed([t[4], t[5], t[6] + 0.5], S.room.slot) : null; }
    const it = S.items[+v.slice(1)], b = it?.stage && !it.rec.hidden && box3Of(it.stage);
    return b && it.slot !== undefined ? S.view.placed([(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2] + (b[5] - b[2]) * 0.7], it.slot) : null;
  }
  const isPoint = v => /^(held|[it]\d+)$/.test(v || "");
  const lookThings = r => {
    const lt = /^t\d+$/.test(r.look || "") && lotThing(+r.look.slice(1)), held = heldOf(r);
    return [...(held ? [["held", "What they're holding"]] : []), ...S.items.map((it, k) => ["i" + k, it.label || "A piece"]).filter((_, k) => !S.items[k].rec.hidden), ...(lt ? [[r.look, `${lt[3]} (on the lot)`]] : [])];
  };

  // ---------------------------------------------------------------- the right-click menu's second lists
  // a row: what it does (scene/controls.js sends the click to ctxDo), its words, and › when it opens a list
  const ctxRow = (what, label, on = false, more = false, off = false) => `<button type="button" class="sc-mi" role="menuitem" data-sc-ctx="${esc(what)}"${on ? ` aria-current="true"` : ""}${off ? " disabled" : ""}><span>${on ? "✓ " : ""}${esc(label)}</span>${more ? `<span aria-hidden="true">›</span>` : ""}</button>`;
  let ctxWho = -1, ctxThing = "";
  // the rows at the top of a Sim's menu
  function ctxSimRows(i) {
    const a = act(i), dis = !sitAble(i);
    if (!a?.stage) return "";
    ctxWho = i;
    const others = S.scene.sims.some((_, j) => j !== i);
    return (isPet(a) || !doList(i).length ? "" : ctxRow("do", "Do", false, true, dis)) + (isPet(a) ? "" : ctxRow("sit", "Sit down on", false, true, dis) + ctxRow("hold", "Hold", false, true, dis))
      + ctxRow("look", "Look at", false, true, dis) + (isPet(a) || isKid(a) ? "" : ctxRow("outfit", "Change outfit", false, true, dis))
      + ctxRow("with", "With another Sim", false, true, !others) + `<div class="sc-mi-sep" role="separator"></div>`;
  }
  // "Sit here" and "Look at it" on a piece in the scene ("i<n>") or a seat on the lot ("t<n>"): the Sims chosen a
  // moment ago first, up to four
  function ctxThingRows(ref, before) {
    ctxThing = ref;
    const n = +ref.slice(1), lot = ref[0] === "t", use = lot ? SEAT_KEYS[lotThing(n)?.[2]] : S.items[n]?.use;
    const order = [...new Set([...before.filter(x => x[0] === "s").map(x => +x.slice(1)), ...S.scene.sims.map((_, i) => i)])].filter(i => act(i)?.stage && !simRec(i).hidden && !simRec(i).locked);
    const sit = use ? order.filter(i => sitAble(i) && wayOn(i, use) && (lot || (simRec(i).seat?.item !== n && freeSeats(i, n).length))).slice(0, 4) : [];
    const look = order.filter(i => !isPet(act(i))).slice(0, before.some(x => x[0] === "s") ? 1 : 2);
    const lies = LIES.has(use);
    return sit.map(i => ctxRow(`here:${i}`, use === "tub" ? `${who(i)} gets in` : SITS.has(use) || lies ? `${lies ? "Lay" : "Sit"} ${who(i)} here` : `Have ${who(i)} use it`)).join("") + look.map(i => ctxRow(`see:${i}`, `${who(i)} looks at it`)).join("")
      + (sit.length || look.length ? `<div class="sc-mi-sep" role="separator"></div>` : "");
  }
  const ctxList = (title, rows) => ctxRow("back", `‹ ${title}`) + `<div class="sc-mi-sep" role="separator"></div><div class="sc-ctxlist">${rows || `<p class="hint">Nothing here yet.</p>`}</div>`;
  async function ctxDo(what) {
    const [w, v] = what.split(/:(.*)/), i = ctxWho, r = simRec(i), a = act(i);
    if (w === "here" || w === "see") {
      ctxClose();
      const n = +ctxThing.slice(1);
      return w === "see" ? lookAtThing(+v, ctxThing) : ctxThing[0] === "t" ? lotSit(+v, n) : sitOn(+v, n);
    }
    if (!r || !a) return ctxClose();
    if (w === "back") return ctxBack();
    if (v === undefined) {
      if (w === "do") return ctxShow(ctxList("Do", doRows(i)));
      if (w === "sit") {
        const here = S.items.map((it, k) => [k, it]).filter(([k, it]) => SITS.has(it.use) && wayOn(i, it.use) && r.seat?.item !== k && freeSeats(i, k).length);
        const adds = ADD_SEATS.filter(([k, , use]) => (ageCode(a) === 5) === (k === "crib") && wayOn(i, use));
        return ctxShow(ctxList("Sit down on", (r.seat ? ctxRow("sit:up", "Stand up") : "") + here.map(([k, it]) => ctxRow(`sit:${k}`, it.label || "A seat")).join("")
          + lotSeats(i).filter(x => SITS.has(x[2])).slice(0, 8).map(([n, label, , far, up]) => ctxRow(`sit:t${n}`, `${label} on the lot, ${up > 1.5 ? "upstairs" : up < -1.5 ? "downstairs" : far < 1 ? "beside them" : `${Math.round(far)} m away`}`)).join("")
          + adds.map(([k, t]) => ctxRow(`sit:+${k}`, `${t}, added here`)).join("")));
      }
      if (w === "hold") {
        const list = await heldList(), h = heldOf(r);
        if (!S.open || $("#scCtx")?.hidden) return;
        return ctxShow(ctxList("Hold", ctxRow("hold:", "Nothing", !h) + list.map(([k, t]) => ctxRow(`hold:${k}`, t, h?.item === k)).join("")));
      }
      if (w === "look") return ctxShow(ctxList("Look at", ctxRow("look:", "Ahead, as posed", !r.look) + ctxRow("look:camera", "The camera", r.look === "camera")
        + S.scene.sims.map((x, j) => j === i ? "" : ctxRow(`look:${x.guid}`, who(j), r.look === x.guid)).join("") + lookThings(r).map(([k, t]) => ctxRow(`look:${k}`, t, r.look === k)).join("")));
      if (w === "outfit") return ctxShow(ctxList("Change outfit", F3D_OUTFITS.map(([k, t]) => ctxRow(`outfit:${k}`, t, k === (r.outfit || "everyday"))).join("") + ctxRow("outfit:+", "Try on…")));
      if (w === "with") return ctxShow(ctxList("With another Sim", S.scene.sims.map((_, j) => j === i ? "" : ctxRow(`with:${j}`, who(j))).join("")));
      return;
    }
    ctxClose();
    if (w === "do") return doThis(i, v);
    if (w === "sit") {
      if (v === "up") return standUp(i);
      if (v[0] === "t") return lotSit(i, +v.slice(1));
      if (v[0] === "+") { const add = ADD_SEATS.find(x => x[0] === v.slice(1)); return addAndSit(i, add[0], wayOn(i, add[2])); }
      return sitOn(i, +v);
    }
    if (w === "hold") return giveThing(i, v);
    if (w === "look") return lookAtThing(i, v);
    if (w === "outfit") return v === "+" ? wardrobeDialog(i) : wearFor(i, v);
    if (w === "with") return withSim(i, +v);
  }
  function withSim(i, j) { S.sel = ["s" + i, "s" + j]; S.rtab = "together"; S.tabSig = S.sel.join() + "|" + (S.lotSel ?? ""); sideAndTop(); redraw(); }
  // (2397) a double bed's far side: a step in front was the middle of the bed, so they get out on their own side of it, facing away from it
  const farSide = s => { const it = S.items[s?.item], me = it?.use === "bed" && it.slots?.[s.slot]; return !!me && it.slots.some(o => (me[0] - o[0]) * Math.sin(me[3]) + (o[1] - me[1]) * Math.cos(me[3]) > 0.2); };
  function offSeat(i) {   // (a step in front of it, facing the same way)
    const r = simRec(i);
    if (farSide(r.seat)) r.place.turn = M.wrap((r.place.turn || 0) + Math.PI);
    const t = r.place.turn || 0;
    const step = r.seat && !SITS.has(S.items[r.seat.item]?.use || "sit") ? -0.6 : 0.6;   // (E8: back from an easel, not into it)
    if (S.items[r.seat?.item]?.use === "tub") climbOut(r);   // (1944: a step in front was the middle of the water)
    else if (r.seat && tableNear(act(i))) { r.place.x += Math.cos(t) * 0.75; r.place.y += Math.sin(t) * 0.75; }   // (beside the chair, not up through the table)
    else { r.place.x -= Math.sin(t) * step; r.place.y += Math.cos(t) * step; }
    upFrom(r);
    r.seat = null; r.stance = ""; r.with = ""; act(i).pending = null;
  }
  // (1402) someone on a seat given a movement made on their feet stood up inside it; one made sitting down keeps them there
  const standsIn = (a, mo) => {
    const end = (mo.lift.length - 1) / mo.fps, rests = [0.1, 0.3, 0.5, 0.7, 0.9].map(u => poseRest(moved({rec: {motion: {...mo, at: 0}}}, M.copySk(a.start0 || a.sk), u * end)));
    return rests.filter(x => x === "stand").length > 2;
  };
  // (1492) and the other way round: put on a seat with one made on their feet, it comes off, and says so (it played standing inside the sofa)
  function moveOff(i) {
    const r = simRec(i), a = act(i), use = S.items[r.seat?.item]?.use;
    if (!a?.sk || !OFF_FEET.has(use)) return;
    const all = copiedMoves(r), stay = all.filter(m => !standsIn(a, m)), n = all.length - stay.length;   // (1513: only those done standing)
    if (!n) return;
    MOTION_REPORTS.delete(r.guid || ""); r.motion = stay[0] || null; delete r.more; a.shown = null;
    if (stay.length > 1) r.more = stay.slice(1);
    toast(`${n > 1 ? `${n} of ${who(i)}'s copied movements are done standing, so they're` : `${stay.length ? "One of " : ""}${who(i)}'s copied movement${stay.length ? "s" : ""} is done standing, so it's`} off now they're ${LIES.has(use) ? "lying down" : "seated"}. Undo puts ${n > 1 ? "them" : "it"} back.`, false, 10000, {one: "seated"});
  }
  async function standUp(i) {
    await change(["s" + i], async () => { offSeat(i); await refresh(); });
    draw(); sideAndTop();
  }
  async function wearFor(i, k) {
    await change(["s" + i], async () => { const r = simRec(i); r.outfit = k === "everyday" ? "" : k; r.oseed = 0; if (r.wear) r.wear = r.wear.hair ? {hair: r.wear.hair, hname: r.wear.hname} : null; act(i).pending = null; await refresh(); });
    sideAndTop();
  }

  // the Furniture tab's "Sit here": who isn't on it already and can be, up to six ("t<n>": a seat on the lot)
  function sitHereHtml(k) {
    const lot = k[0] === "t", use = lot ? SEAT_KEYS[lotThing(+k.slice(1))?.[2]] : S.items[k]?.use;
    if (!use) return "";
    const able = S.scene.sims.map((_, i) => i).filter(i => sitAble(i) && wayOn(i, use) && (lot || (simRec(i).seat?.item !== k && freeSeats(i, k).length))).slice(0, 6);
    // (1948: someone too young for a hot tub had no button, and nothing said why; 1946: a sunken one with no floor round it hangs in the air)
    const young = use === "tub" ? S.scene.sims.map((_, i) => i).filter(i => sitAble(i) && usesOf(act(i)).length && !wayOn(i, use)) : [];
    const also = (young.length ? `<p class="hint">${esc(andList(young.slice(0, 3).map(i => who(i)).concat(young.length > 3 ? ["others"] : [])))} can't get in: the game has no soaking pose for their age.</p>` : "")
      + (!lot && S.items[k].stage?.holes && !S.scene.room && !S.scene.lot ? `<p class="hint">It's sunk into the floor, so it looks best in a room or on a lot.</p>` : "");
    if (!able.length) return S.scene.sims.length ? also : `<p class="hint">Add a Sim to put them ${use === "tub" ? "in" : "on"} it.</p>` + also;
    return `<div class="sc-field"><span>${use === "tub" ? "Get in" : LIES.has(use) ? "Lay here" : SITS.has(use) ? "Sit here" : "Use it"}</span><div class="sc-tools">${able.map(i => `<button type="button" class="btn small" data-sc-sithere="${i}|${k}"${S.playing ? " disabled" : ""}>${esc(who(i))}</button>`).join("")}</div></div>` + also;
  }
  // (E7) the game's loop of the way they're sitting or lying: seen here, kept at a moment, or put on the timeline
  const seatMoves = a => /^(o|u)-/.test(a?.rec.stance || "") && !isKid(a) && !isPet(a);
  function seatPlayHtml(a) {
    if (!seatMoves(a)) return "";
    const on = S.playing?.move?.key === "seat:" + a.rec.stance, dis = a.busy || a.rec.locked || (S.playing && !on);
    return `<div class="sc-tools">` + (on ? `<button type="button" class="btn small" data-sc-do="scMoveStop">Stop</button><button type="button" class="btn small primary" data-sc-do="scMoveHold" title="Keep the pose they're in now, to change by hand">Hold this moment</button>`
      : `<button type="button" class="btn small" data-sc-do="scSeatPlay" title="The game's own movement for this, round and round"${dis ? " disabled" : ""}>See them move</button>`) + `</div>`;
  }

  // ---------------------------------------------------------------- moments kept
  // a skeleton posed so that its bones are where an animation's frame has them (bones: [bone number] = {q, t} in the
  // Sim's own space); the bones with no number keep their place on the one they hang from
  function poseFrom(sk, bones) {
    const out = M.copySk(sk), W = [];
    out.num.forEach((n, i) => {
      const p = out.parent[i], P = p < 0 ? null : W[p], b = n >= 0 ? bones[n] : null;
      if (b) {
        out.q[i] = P ? M.qmul(M.conj(P.q), b.q) : b.q.slice();
        out.t[i] = P ? M.qrot(M.conj(P.q), M.sub(b.t, P.t)) : b.t.slice();
      }
      W[i] = P ? {q: M.qmul(P.q, out.q[i]), t: M.add(M.qrot(P.q, out.t[i]), P.t)} : {q: out.q[i], t: out.t[i]};
    });
    return out;
  }
  // (E5) an interaction stopped where it is, both kept as they are at that moment: their own poses from then on
  // (2383) held asleep, their eyes stay shut: marked on the pose itself (shut), so it goes when another pose is put on them
  const SLEEPERS = {bedspoon: [0, 1], cribtuck: [1]};
  async function holdPair() {
    const p = S.playing;
    if (!p?.key || !p.who?.every(a => a?.sk && a.shown?.bones)) return;
    const kept = p.who.map((a, n) => ({a, i: S.actors.indexOf(a), shut: !!SLEEPERS[p.key]?.includes(n), sk: poseFrom(a.sk, a.shown.bones), place: {...a.rec.place}})).filter(x => x.i >= 0);
    stopPlay();
    await change(kept.map(x => "s" + x.i), async () => {
      for (const {a, i, sk, place, shut} of kept) {
        const r = simRec(i);
        a.pins = null; a.pending = null;
        if (r.seat || /^(o|u|c|b)-/.test(r.stance || "")) { r.seat = null; r.stance = ""; r.with = ""; }   // (held where the interaction has them, no longer in a seat's own pose)
        Object.assign(r.place, place); r.hands = ""; r.look = "";
        await refresh();
        if (a.sk && a.sk.q.length === sk.q.length) { a.sk.q = sk.q; a.sk.t = sk.t; if (shut) a.sk.shut = true; else delete a.sk.shut; express(a); }
      }
    });
    for (const {a} of kept) posed(a);
    draw(); sideAndTop();
  }
