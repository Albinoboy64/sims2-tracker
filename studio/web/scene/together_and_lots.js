  // ---------------------------------------------------------------- two Sims together
  const pieceFor = where => S.items.find(it => it.slots.length > 1 && it.use === (where === "sofa" ? "sit" : where) && !it.rec.hidden);
  // (8.47) somewhere to sit with a baby: the carrier's own seat, or the first free one; {k: the piece, sl: its seat} or null
  function babySeat(a) {
    const own = a?.rec?.seat, ok = it => it && it.use === "sit" && !it.rec.hidden;
    if (own && ok(S.items[own.item])) return {k: own.item, sl: own.slot};
    for (const [k, it] of S.items.entries()) {
      const sl = ok(it) ? it.slots.findIndex((_, n) => !S.actors.some(x => x.rec?.seat?.item === k && x.rec.seat.slot === n)) : -1;
      if (sl >= 0) return {k, sl};
    }
    return null;
  }
  // (8.47) a hot tub's two seats for two: the first, and the next corner round, turned a quarter to its left
  const tubSeats = it => { const s0 = it.slots[0], k = it.slots.findIndex(s => Math.abs(M.wrap(s[3] - s0[3] - Math.PI / 2)) < .01); return k > 0 ? [0, k] : null; };
  // (2397) what two do in bed or on a sofa is played from one spot between them, and they were left standing there, one inside the other: each has
  // a place on it from the start, the one nearest where the animation has them (two: [[i, x, y], ...]), and is there after. Already on it, side by
  // side, they stay as they were. With no place free (somebody else is on it), a step in front.
  function leaveOn(k, two, key) {
    const [r, q] = two.map(([i]) => simRec(i));
    if (r.seat?.item === k && q.seat?.item === k && r.seat.slot !== q.seat.slot) return two.forEach(([i]) => { seatPlace(i, true); moveOff(i); });
    r.seat = q.seat = null;
    const use = S.items[k].use, far = ([, x, y], [, sx, sy]) => Math.hypot(x - sx, y - sy), free = freeSeats(two[0][0], k);
    const want = key === "bedspoon" ? "u-sleepside" : use === "bed" ? "o-relax" : "";
    const best = free.flatMap(s => free.filter(t => t !== s).map(t => [s, t])).sort((a, b) => far(two[0], a[0]) + far(two[1], a[1]) - far(two[0], b[0]) - far(two[1], b[1]))[0] || [free[0]];
    two.forEach(([i], n) => {
      const pk = waysOf(act(i)).some(p => p[0] === want) ? want : wayOn(i, use);
      sitIn(i, {item: k, slot: best[n] ? best[n][0] : n, pk});
      if (!best[n] || !pk) offSeat(i);
    });
  }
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
      .catch(e => { S.kidPairs = false; S.kidPairsErr = couldnt("get the interactions for children and pets", e.message || "the tracker didn't answer"); })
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
    return S.kidPairs.filter(p => p[2] === kind && (p[3] !== "crib" || cribFor(p[0], swap ? a : b) >= 0) && (p[3] !== "seat" || babySeat(swap ? b : a))).map(([k, lab, , d]) => [k, lab, d, "ab", {kid: true, swap}]);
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
    return S.kidPairs.filter(p => p[2] === "a2a" && (!["sofa", "bed", "tub"].includes(p[3]) || pieceFor(p[3]))).map(([k, lab, , d]) => [k, lab, d, "ab", {kid: true, swap: false}]);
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
    let got, up = false, between = null;
    const last = S.done.at(-1), APART = 0.6;   // (1579: metres between two Sims left standing after a hug)
    await change(["s" + i, "s" + j, "bg"], async () => {
      busy(`Getting ${A.sim.first} and ${B.sim.first} ready`);
      try {
        const ofSave = x => /^[0-9a-f]{8}$/.test(x.sim.guid);   // (1571: a photo Sim isn't)
        const ha = hoodOf(A.rec), hb = hoodOf(B.rec);   // (0.22: from two neighbourhoods, Studio's own route; only their ages and sexes count)
        got = await api(info[4]?.pet ? `/api/studio/kidpair.json?${new URLSearchParams({pair: key, aa: ageCode(A), sa: sexOf(A), pet: info[4].pet})}`
          : info[4]?.kid ? `/api/studio/kidpair.json?${new URLSearchParams({pair: key, aa: ageCode(A), sa: sexOf(A), ab: ageCode(B), sb: sexOf(B)})}`
          : !ofSave(A) || !ofSave(B) ? `/api/studio/pair.json?${new URLSearchParams({pair: key, aa: ageCode(A), sa: sexOf(A), ab: ageCode(B), sb: sexOf(B)})}`
          : ha === hb ? `/api/face3d/${encodeURIComponent(ha)}/pair.json?pair=${encodeURIComponent(key)}&a=${A.sim.guid}&b=${B.sim.guid}`
          : `/api/studio/pair.json?${new URLSearchParams({pair: key, a: A.sim.guid, ha, b: B.sim.guid, hb})}`);
        if (got?.error || !got?.a || !got?.b) throw new Error(got?.error || "the animation couldn't be read");
      } catch (e) { got = null; S.err = couldnt("play that", e.message || "the tracker didn't answer"); return; }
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
      const pa = simRec(i).place;
      let t = pa.turn || 0;
      if (info[2] === "crib") {   // (1.05: the carrier at the crib's route node, facing it; the baby's half is in the carrier's frame)
        const k = cribFor(key, B), it = S.items[k], o = got.crib;
        if (!it || !o) { got = null; S.err = "Couldn't play that: the crib isn't there any more. Add one under On furniture."; return; }
        const p = it.rec.place, tt = p.turn || 0, c = Math.cos(tt), sn = Math.sin(tt);
        const spot = {x: p.x + c * o[0] - sn * o[1], y: p.y + sn * o[0] + c * o[1], turn: tt + o[3]};
        simRec(i).seat = null; Object.assign(simRec(i).place, spot); for (const x of [i, j]) putUp(simRec(x), pieceUp(it));
        if (key === "cribput") { simRec(j).seat = {item: k, slot: 0}; simRec(j).stance = "u-cribawake"; }   // (where they'll be after)
        // (lifting out: still in the crib until the clip ends, so Stop or a reload partway leaves them there; me.after)
        if (key !== "cribtuck") { simRec(j).with = ""; act(j).pending = null; }
        Object.assign(simRec(j).place, spot);
      } else if (info[2] === "seat") {   // (8.47: sitting with a baby in arms, and still sitting there after)
        const at = babySeat(A), sit = (A.stage?.object_poses || []).find(p => p[2] === "sit")?.[0] || "u-crossleg";
        if (!at) { got = null; S.err = "Couldn't play that: there's nowhere free to sit. Add a seat under On furniture."; return; }
        const r = simRec(i);
        if (r.seat?.item !== at.k || r.seat.slot !== at.sl) { r.seat = {item: at.k, slot: at.sl}; r.stance = sit; r.with = ""; A.pending = null; }
        seatPlace(i, true); simRec(j).seat = null; Object.assign(simRec(j).place, simRec(i).place); putUp(simRec(j), simRec(i).place.z); moveOff(i);
      } else if (info[2] === "tub") {   // (8.47: each in their own seat, soaking there before and after)
        const it = pieceFor("tub"), k = S.items.indexOf(it), two = it && tubSeats(it);
        if (!two) { got = null; S.err = "Couldn't play that: the hot tub isn't there any more. Put one in with Add…, under Furniture."; return; }
        [i, j].forEach((x, n) => { Object.assign(simRec(x), {seat: {item: k, slot: two[n]}, stance: "u-tubsoak", with: ""}); act(x).pending = null; seatPlace(x, true); moveOff(x); });
      } else if (info[2] === "sofa" || info[2] === "bed") {
        const it = pieceFor(info[2]), s0 = it.slots[0], s1 = it.slots[1];
        const o = info[2] === "sofa" ? s0 : [(s0[0] + s1[0]) / 2, (s0[1] + s1[1]) / 2, 0, s0[3]];
        const p = it.rec.place, tt = p.turn || 0, c = Math.cos(tt), sn = Math.sin(tt);
        const spot = {x: p.x + c * o[0] - sn * o[1], y: p.y + sn * o[0] + c * o[1], turn: tt + o[3]};
        // (2397) each to their own side of it; only while it plays are they both at the spot between them
        const cc = Math.cos(spot.turn), ss = Math.sin(spot.turn), hips = [[i, A, got.a], [j, B, got.b]].map(([x, a, g]) => { const [hx, hy] = frameReader(g).bonesAt(0)[a.sk?.num[a.sk.at.pelvis]]?.t || [0, 0]; return [x, spot.x + cc * hx - ss * hy, spot.y + ss * hx + cc * hy]; });
        leaveOn(S.items.indexOf(it), hips, key);
        await refresh();
        between = {spot, z: pieceUp(it)};
      } else {
        for (const x of [i, j]) if (simRec(x).seat) { offSeat(x); up = true; }   // (1404: a hug on a sofa played inside it)
        t = pa.turn || 0;   // (out of a hot tub they face away from it)
        const dd = typeof got.dist === "number" ? got.dist : info[2];
        if (up) {   // (1579: stood up for it where somebody else was standing)
          const by = roomBy(pa, pa, [-0.35, -0.3, 0.35, Math.max(APART, +dd || 0) + 0.3], [i, j]);
          if (by) { pa.x += by[0]; pa.y += by[1]; }
        }
        Object.assign(simRec(j).place, info[2] === "shared" || info[2] === "carried" ? {...pa} : {x: pa.x - dd * Math.sin(t), y: pa.y + dd * Math.cos(t), turn: M.wrap(t + Math.PI)});
        putUp(simRec(j), pa.z);   // (1584: and on the same floor)
      }
    });
    if (!got || !S.open) return sideAndTop();
    const kept = between && [i, j].map(x => ({...simRec(x).place}));
    if (between) for (const x of [i, j]) { Object.assign(simRec(x).place, between.spot); putUp(simRec(x), between.z); }
    unmoved(from, spots);   // (1.06 review: the baby taken to the carrier's spot doesn't fade from lying in the crib)
    render();
    if (up) { bringIn(i, 120); render(); }   // (off their seats and half out of the picture)
    const runs = [[A, frameReader(got.a)], [B, frameReader(got.b)]], t0 = performance.now();
    const me = S.playing = {who: [A, B], raf: 0, key, loopMs: Math.max(...runs.map(([, r]) => r.frames / r.fps)) * 1000};
    if (up || info[2] === "tub" || info[2] === "seat") me.after = () => setTimeout(() => { if (S.open && !S.playing) refresh(); }, 0);   // (soaking again)
    if (between) me.after = () => [A, B].forEach((a, n) => { const p = a.rec.place; delete p.z; Object.assign(p, kept[n]); });   // (2397: back to their own sides)
    // (1579) a hug that stops left them standing inside each other: a step apart, in the hug's own step of Undo
    const made = S.done.at(-1) !== last ? S.done.at(-1) : null;
    if (made && !["crib", "seat", "tub", "sofa", "bed", "carried"].includes(info[2])) {
      const then = me.after;
      me.after = () => {
        const p = simRec(i)?.place, q = simRec(j)?.place;
        if (act(i) === A && act(j) === B && Math.hypot(q.x - p.x, q.y - p.y) < APART - 0.01) {
          const w = p.turn || 0;
          Object.assign(q, {x: p.x - APART * Math.sin(w), y: p.y + APART * Math.cos(w), turn: info[2] === "shared" ? M.wrap(w + Math.PI) : q.turn});
          made.after = made.parts.map(take);
        }
        then?.();
      };
    }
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
        if (key === "bedspoon") { const sk = feetUp(poseFrom(x.sk, bones), x.stage); bones = M.bonesOf(sk, M.world(sk)); }   // (2398)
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
  // (1584) sits: they've just been put on it, so at its height too: up on a platform, or a chair of the lot's own on another level,
  // which carries its height in its drawing (lotPiece). They sank through the floor. Raised or lowered since by hand, they stay as they are
  const pieceUp = it => { const m = /^lot_\d+_\d+_([mp])(\d+)/.exec(it?.rec.model || ""); return (it?.rec.place.z || 0) + (m ? (m[1] === "m" ? -1 : 1) * m[2] / 1000 : 0) + (it?.stage?.sink || 0); };   // (sink: a sunken hot tub's seats, tubs.js)
  const putUp = (r, z) => { if (Math.abs(z || 0) > 0.0005) r.place.z = Math.max(-10, Math.min(10, Math.round(z * 1000) / 1000)); else delete r.place.z; };
  function seatPlace(i, sits = false) {
    const r = simRec(i), it = S.items[r.seat?.item], sl = it?.slots?.[r.seat?.slot];
    if (!it) { r.seat = null; return; }
    if (!sl) return;   // (its drawing isn't here yet)
    const p = it.rec.place, t = p.turn || 0, c = Math.cos(t), sn = Math.sin(t);
    Object.assign(r.place, {x: p.x + c * sl[0] - sn * sl[1], y: p.y + sn * sl[0] + c * sl[1], turn: t + sl[3]});
    if (sits) putUp(r, pieceUp(it));
  }

  // ---------------------------------------------------------------- adding and taking away
  function freeSpot() {   // the next place along the row, to the right of everyone already there
    const xs = S.scene.sims.map(r => r.place.x);
    return {x: xs.length ? Math.min(...xs) - GAP : 0, y: 0, turn: 0};
  }
  async function addSims(guids, hood = S.scene.hood) {
    hood ||= S.scene.hood;
    try { await hoodData(hood); } catch (e) { return toast(couldnt(`open ${hoodLabel(hood)}`, e.message || "it didn't answer"), true); }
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
      selectNew(fresh.map(g => "s" + S.scene.sims.findIndex(r => sameSim(r, g, hood))));   // (8.37, item 28: everyone just added, not only the first two)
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
  async function newItem(key, model = "", name = "") {
    if (S.scene.items.length >= MAX_PIECES) { toast(`A scene holds up to ${MAX_PIECES} pieces of furniture.`); return null; }
    const label = name || (furniture().find(o => o[0] === key) || [key, key])[1];
    const rec = {key, label, place: {x: 0, y: 0, turn: 0}, hidden: false, locked: false, ...(model ? {model} : {})};   // (0.43: a style of its own)
    S.scene.items.push(rec);
    const it = {key, rec, stage: null, use: "", slots: [], label, err: "", slot: undefined};
    S.items.push(it);
    busy(`Fetching the ${label.toLowerCase()}`);
    await loadItem(it);
    busy("");
    if (it.err) { S.scene.items.pop(); S.items.pop(); S.err = it.err; return null; }
    const b = pieceBox(it.stage), k = S.scene.items.length - 1, along = k ? (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 1.9 : key === "plant" && b.x1 - b.x0 < 1 ? 0.8 : 0;   // (a small thing beside the first Sim, not hidden behind them)
    Object.assign(rec.place, {x: along - (b.x0 + b.x1) / 2, y: -0.75 - b.y1});
    return it;
  }
  // one added on its own: moved to the nearest clear place where its usual spot is through a wall or another piece (1942, 1943)
  async function newClear(...what) {
    const it = await newItem(...what), q = it && pieceBox(it.stage);
    if (it && (it.stage.holes || q.z1 > 0.2 && q.z0 < 1)) {
      const p = it.rec.place, by = roomBy({x: 0, y: 0, z: 0}, {...p}, [q.x0, q.y0, q.x1, q.y1], [], it);
      if (by) { p.x += by[0]; p.y += by[1]; }
      else toast("There's no clear place for it, so something's in the way. Drag it to where you want it.", false, 8000, {one: "room"});
    }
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
      try { await ready3d(); } catch (e) { if (e.message) S.err = couldnt("change the style", e.message); return; }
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
        if (sl < 0) { offSeat(i); return; }   // (2021)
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
      try { await ready3d(); } catch (e) { if (e.message) S.err = couldnt("add the sectional sofa", e.message); return; }   // (its styles come from the game's files)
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
    if (!await change(["items"], async () => { await newClear(p.key, p.id); })) return;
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
  const lotQuery = l => `${l.things ? "&things=1" : ""}${l.at ? `&at=${l.at.map(c => +c.toFixed(3)).join(",")}` : ""}${l.level ? `&level=${l.level}` : ""}${l.gone?.length ? `&gone=${l.gone.join(",")}` : ""}${l.things && litNow() ? "&lit=1" : ""}${l.things && l.on ? "&on=1" : ""}`;
  const litNow = () => LOT_LIT.includes(S.scene.light) || (S.scene.light === "game" && GS.to === "night");   // (phase 3.3: lamps on at the game's night)
  // (Phase 6) a lot from the Lot maker runs back from its street along x, so a quarter turn puts its street side
  // towards the camera, as "As built" does for the game's own lots
  const lotTurn = l => (l.turn || 0) + (l.made ? Math.PI / 2 : 0);
  const roomId = () => S.scene.lot?.made ? `made|${S.scene.lot.made.key}|${S.scene.lot.where || "front"}` : S.scene.lot ? `lot|${S.scene.hood}|${S.scene.lot.id}|${S.scene.lot.where || "front"}${lotQuery(S.scene.lot)}` : S.scene.room ? S.scene.room.floor + "|" + S.scene.room.wall : "";
  // (fetched each time it's asked for, not kept: quick, and a lot saved again in the game shows as it is now)
  async function loadLot(fromDialog = false) {
    const want = S.scene.lot, id = roomId();
    if (S.room?.id === id) { S.room.rec.place.turn = lotTurn(want); return; }   // (only turned: the view keeps this place)
    try {
      const near = S.lotNear; S.lotNear = false;   // (13d: a floor chosen from where it has none: its nearest spot)
      const r = want.made ? await api("/api/studio/lots/view", {...want.made, hood: S.scene.hood, where: want.where || "front"})   // (Phase 6: a lot from the Lot maker, drawn as its 3D view is)
        : await api(`/api/studio/lot.json?hood=${encodeURIComponent(S.scene.hood)}&id=${want.id}&where=${want.where || "front"}${lotQuery(want)}${near ? "&near=1" : ""}`);
      if (r?.error || !r?.body) throw new Error(r?.error || "the tracker didn't answer");
      S.room = {id, key: "room", rec: {place: {x: 0, y: 0, turn: lotTurn(want)}}, stage: r, slot: undefined};
      if (/^Couldn't put the scene on that lot/.test(S.err || "")) S.err = "";   // (1179: it is on it now)
      if (near && r.lot?.spot && S.scene.lot === want) { S.scene.lot = {...want, at: r.lot.spot}; S.room.id = roomId(); }
    } catch (e) {
      S.room = null;
      if (fromDialog && S.scene.lot === want) S.scene.lot = null;   // (one chosen that can't be drawn isn't kept; a saved scene keeps its lot)
      const w = why(e);
      S.err = `Couldn't put the scene on that lot: ${stopped(w)}${/saved/.test(w) ? " Save the lot in the game, then try again." : /file couldn/.test(w) ? "" : " Try again."}`;
    }
  }
  // ---- (1.05, C) life on a lot: ceiling fans and windmills turn with the game's own clips, and a door opens as a Sim
  // stands in it, away from them (the game's two door clips, one each way), then shuts again when they've gone (the
  // lot's "moves": bones the lot's moving parts are bound to, posed here 30 times a second); and with "flicker", its
  // moving textures (candle flames, screens: the view moves them as it draws) drawn again 15 times a second
  const LOT_DOOR_NEAR = 0.8;   // (m from where a Sim stands in a doorway: ours, about a step either side of it)
  const lotLife = {raf: 0, t0: 0, last: 0, flick: 0, doors: new Map(), clips: new WeakMap(), view: null, room: null};
  const lotClip = c => { let d = lotLife.clips.get(c); if (!d) { d = new Float32Array(Uint8Array.from(atob(c.data), ch => ch.charCodeAt(0)).buffer); lotLife.clips.set(c, d); } return d; };
  const lotSims = () => {   // (the Sims' places in the lot's own turn)
    const tn = -(S.room.rec.place.turn || 0), c = Math.cos(tn), sn = Math.sin(tn);
    return shown().map(a => a.rec.place).filter(Boolean).map(p => [c * (p.x || 0) - sn * (p.y || 0), sn * (p.x || 0) + c * (p.y || 0)]);
  };
  const atDoor = (m, sims) => Math.abs(m.at[2]) < 1.2 ? sims.find(([x, y]) => Math.hypot(x - m.at[0], y - m.at[1]) < LOT_DOOR_NEAR) : null;   // (who stands at that door, on the floor shown)
  const swungFrom = (m, near) => {   // (swung away from the Sim: the clip that opens to the other side)
    const side = (near[0] - m.at[0]) * m.north[0] + (near[1] - m.at[1]) * m.north[1] >= 0 ? 1 : -1;
    return Math.max(0, m.swing.indexOf(-side));
  };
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
    const sims = lotSims();
    const bones = [];
    for (const m of moves) {
      let clip = m.clips[0], f;
      if (m.kind === "door") {
        const d = lotLife.doors.get(m.n) || {p: 0, k: 0};
        const near = atDoor(m, sims);
        if (near && d.p === 0) d.k = swungFrom(m, near);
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
    } catch (e) { S.room = null; if (S.scene.room === want) S.scene.room = null; S.err = couldnt("make the room", e.message || ""); }
  }
  async function roomDialog() {
    busy("Reading the game's floors and walls");
    let m = null;
    try { m = await api("/api/studio/rooms"); } catch {}
    busy("");
    if (!m || m.error) { S.err = couldnt("list the game's floors and walls", (m && m.error) || "the tracker didn't answer"); return render(); }
    const now = S.scene.room || {floor: m.floors[0]?.[0], wall: m.walls[0]?.[0]};
    const sel = (id, list, v) => `<select id="${id}">${list.map(([k, t]) => `<option value="${esc(k)}"${k === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
    dialog("A room", field("Floor", sel("scRoomFloor", m.floors, now.floor)) + `<div id="scRoomFloorPics"></div>` + field("Walls", sel("scRoomWall", m.walls, now.wall)) + `<div id="scRoomWallPics"></div>`
      + `<p class="hint">A floor and three walls in the game's own coverings, behind and under everyone.</p>`
      + `<div class="sc-dlg-end">${S.scene.room ? `<button type="button" class="btn" id="scRoomOff">No room</button>` : ""}<button type="button" class="btn primary" id="scRoomGo">Use this room</button></div>`, box => {
      const go = async room => {
        closeDialog();
        if (room && (!room.floor || !room.wall)) return;
        await change(["bg"], async () => {
          const was = S.scene.room;
          const wasLot = S.scene.lot;
          S.scene.room = room;
          if (room) S.scene.lot = null;   // (a room or a lot, not both)
          await loadRoom();
          if (room && !S.room) { S.scene.room = was; S.scene.lot = wasLot; if (was || wasLot) await loadRoom(); }   // (one that couldn't be made isn't kept; the one before is drawn again)
        });
        render();
      };
      for (const [id, rows, what] of [["scRoomFloor", m.floors, "a floor"], ["scRoomWall", m.walls, "walls"]]) {
        const s = box.querySelector("#" + id), mark = picGrid(box.querySelector(`#${id}Pics`), {rows, what, now: () => s.value, pic: coverPic, pick: k => { s.value = k; }});
        s.addEventListener("change", mark);
      }
      box.querySelector("#scRoomGo").onclick = () => go({floor: box.querySelector("#scRoomFloor").value, wall: box.querySelector("#scRoomWall").value});
      box.querySelector("#scRoomOff") && (box.querySelector("#scRoomOff").onclick = () => go(null));
    });
  }
  const WHERE = [["front", "In front of the buildings"], ["inside", "Among the buildings"], ["middle", "The middle of the lot"]];
  const TURNS = [[0, "As built"], [Math.PI / 2, "A quarter turn left"], [Math.PI, "A half turn"], [-Math.PI / 2, "A quarter turn right"]];
  async function lotSceneDialog() {
    let got = null;
    try { got = await api(`/api/studio/lots.json?hood=${encodeURIComponent(S.scene.hood)}`); } catch {}
    if (!got?.lots) { S.err = couldnt("list the neighbourhood's lots", {message: got?.error}); return render(); }
    const now = S.scene.lot || {id: got.lots[0]?.id, where: "front", turn: 0, things: true};
    if (S.lotList?.hood === S.scene.hood) S.lotList.lots = got.lots;
    dialog("A lot", got.lots.length ? field("Lot", `<select id="scLotId">${got.lots.map(l => `<option value="${l.id}"${l.id === now.id ? " selected" : ""}>${esc(l.name)} · ${esc(l.kind)}${l.size ? " · " + esc(l.size) : ""}</option>`).join("")}</select>`) + `<div id="scLotPics"></div>`
        + field("Where the scene is", `<select id="scLotWhere">${WHERE.map(([k, t]) => `<option value="${k}"${k === (now.where || "front") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
        + field("Turn the lot", `<select id="scLotTurn">${TURNS.map(([k, t]) => `<option value="${k}"${Math.abs(k - (now.turn || 0)) < 1e-6 ? " selected" : ""}>${t}</option>`).join("")}</select>`)
        + `<label class="sc-check"><input type="checkbox" id="scLotThings"${now.things ? " checked" : ""}> Things on the lot</label>`
        + `<p class="hint">The lot from its saved file: ground, walls and roofs as the neighbourhood view shows them, and the game's own furniture and objects where they stand.</p>`
        + `<div class="sc-dlg-end">${S.scene.lot ? `<button type="button" class="btn" id="scLotOff">No lot</button>` : ""}<button type="button" class="btn primary" id="scLotGo">Use this lot</button></div>`
      : `<p class="hint">This neighbourhood has no lot files yet.</p>`, box => {
      const go = lot => { closeDialog(); return useLot(lot); };
      const ls = box.querySelector("#scLotId");
      if (ls) ls.addEventListener("change", picGrid(box.querySelector("#scLotPics"), {rows: got.lots.map(l => [String(l.id), l.name, l.kind]), what: "a lot", wide: true, now: () => ls.value, pic: lotPicUrl, pick: k => { ls.value = k; }}));
      box.querySelector("#scLotGo")?.addEventListener("click", () => {
        const id = +box.querySelector("#scLotId").value, l = got.lots.find(x => x.id === id), was = S.scene.lot;
        const kept = was?.id === id ? Object.fromEntries(["level", "walls", "top", "gone", "on"].filter(k => was[k]).map(k => [k, was[k]])) : {};   // (13d: the same lot again keeps its floor, walls and things taken off)
        go({id, name: (l?.name || "").slice(0, 120), where: box.querySelector("#scLotWhere").value, turn: +box.querySelector("#scLotTurn").value, things: box.querySelector("#scLotThings").checked, ...kept});
      });
      box.querySelector("#scLotOff")?.addEventListener("click", () => go(null));
    });
  }
  // (8.47) a thing taken off a lot in another of its colours, the game's or Downloads', as Buy mode offers them: the list asked for once a
  // thing, the first time its panel's shown
  const THING_COLOURS = new Map();
  function thingColours(k) {
    const r = S.scene.items[k], lm = LOT_MODEL.exec(r.model || "");
    if (!lm) return "";
    const key = `${S.scene.hood}|${lm[1]}|${lm[2]}`, got = THING_COLOURS.get(key);
    if (!got) {
      THING_COLOURS.set(key, {wait: true});
      api(`/api/studio/lotthing.json?hood=${encodeURIComponent(S.scene.hood)}&id=${lm[1]}&n=${lm[2]}&colours=1`).catch(e => ({error: why(e)})).then(a => {
        THING_COLOURS.set(key, a); if (a.error) setTimeout(() => THING_COLOURS.delete(key), 5000);
        if (S.open) sideAndTop();
      });
    }
    if (!got || got.wait) return `<p class="hint">Reading its colours…</p>`;
    if (got.error) return `<p class="hint">${esc(couldnt("list its colours", {message: got.error}))}</p>`;
    return (got.parts || []).map(p => field(`${esc(p.label)} colour`, `<select data-sc-dress="${esc(p.subset)}"${r.locked || S.playing ? " disabled" : ""}>`
      + p.colours.map(([m, t]) => `<option value="${esc(m)}"${m === (r.dress?.[p.subset] || p.now) ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)).join("");
  }
  async function dressThing(k, subset, material) {
    const it = S.items[k];
    if (!it || S.scene.items[k]?.model !== it.rec.model) return;
    const was = {stage: it.stage, use: it.use, slots: it.slots, label: it.label}, wasDress = it.rec.dress;
    await change(["items"], async () => {
      it.rec.dress = {...(wasDress || {}), [subset]: material}; it.err = "";
      busy("Fetching that colour");
      await loadItem(it);
      busy("");
      if (it.err) { S.err = `Couldn't change the colour: ${it.err.replace(/^Couldn't add the [^:]*: /, "")}`; it.rec.dress = wasDress; it.err = ""; Object.assign(it, was); return; }
      await refresh();
    });
    render();
  }
  async function addItem(key) {
    let it = null;
    if (!await change(["items"], async () => { it = await newClear(key); })) return;
    if (it) S.sel = ["i" + (S.scene.items.length - 1)];
    render();
  }
  // pieces taken out of the list, the seats on the ones after them renumbered (a part of "sims", for Undo)
  function dropItems(drop) {
    const keep = S.scene.items.map((r, k) => !drop(r, k)), moved = [];
    let n = 0; keep.forEach(k => moved.push(k ? n++ : -1));
    S.scene.items = S.scene.items.filter((_, k) => keep[k]); S.items = S.items.filter((_, k) => keep[k]);
    S.scene.sims.forEach(r => { if (/^i\d+$/.test(r.look || "")) { const to = moved[+r.look.slice(1)]; r.look = to >= 0 ? "i" + to : ""; } });   // (E9)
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
    try { img = await createImageBitmap(f); } catch { return toast(`Couldn't use that picture: ${Studio.badPicture(f)}`, true); }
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
    } catch (e) { busy(""); toast(couldnt("keep that picture", e.message || ""), true); }
  }
  // (Phase 5, P13) a photo from the neighbourhood's Album (the game's own snapshots the tracker keeps) behind the scene:
  // fetched from the tracker and kept as the player's own picture would be, so the Album's copy is never changed
  async function albumDialog() {
    const h = S.scene.hood || current;
    let pics;
    try { pics = ((await hoodData(h)).pictures || []).slice().sort((a, b) => (b.taken || 0) - (a.taken || 0)); }
    catch (e) { return toast(couldnt("list the Album's photos", e.message), true); }
    const url = (n, thumb) => `/api/pic/${encodeURIComponent(h)}/${encodeURIComponent(n)}${thumb ? "?thumb=1" : ""}`;
    dialog("A photo from the Album", pics.length ? `<p class="hint">The game's snapshots of this neighbourhood, as in the Album.${pics.length > 200 ? " The newest 200." : ""}</p><div class="sc-albumpick">`
        + pics.slice(0, 200).map((p, k) => `<button type="button" class="sc-albumpic" data-sc-album="${k}" title="${esc(p.caption || p.name)}"><img src="${esc(url(p.name, true))}" alt="${esc(p.caption || "A photo")}" loading="lazy"></button>`).join("") + `</div>`
      : `<p class="hint">This neighbourhood's Album has no photos yet. Snapshots taken in the game appear there.</p>`, box => {
      box.addEventListener("click", async e => {
        const b = e.target.closest("[data-sc-album]");
        if (!b) return;
        closeDialog();
        let blob;
        try { blob = await apiRaw(url(pics[+b.dataset.scAlbum].name)).then(r => r.blob()); }
        catch (er) { return toast(couldnt("use that photo", er.message), true); }
        await ownPicture(blob);
      });
    });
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
  const lotTop = (walls = S.scene.lot?.walls) => {
    const info = lotInfo(), f = info?.floors || [], L = S.scene.lot?.top || (walls ? info?.level || 1 : 0);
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
    if (l.made) return fold("lot", "The lot", field("Where", `<select id="scLotAt"${dis}>${WHERE.map(([k, t]) => `<option value="${k}"${k === (l.where || "front") ? " selected" : ""}>${t}</option>`).join("")}</select>`) + field("Turn", `<select id="scLotSpin"${dis}>${TURNS.map(([k, t]) => `<option value="${k}"${Math.abs(k - (l.turn || 0)) < 1e-6 ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + field("Walls", sel("scLotWalls", [["", "Up"], ["cut", "Cut away"], ["down", "Down"]], l.walls || ""))
      + `<p class="hint">From the Lot maker, as it was when you chose Use in a scene.</p>`);   // (Phase 6: nothing on it yet, and no one lives there)
    // (Part 7) where on the lot, its turn and the things on it, changed here after choosing it in Setting
    return fold("lot", "The lot", field("Where", `<select id="scLotAt"${dis}>${WHERE.map(([k, t]) => `<option value="${k}"${k === (l.where || "front") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + field("Turn", `<select id="scLotSpin"${dis}>${TURNS.map(([k, t]) => `<option value="${k}"${Math.abs(k - (l.turn || 0)) < 1e-6 ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<label class="sc-check"><input type="checkbox" id="scLotStuff"${l.things ? " checked" : ""}${dis}> Things on the lot</label>`
      + `<label class="sc-check" title="Every television, computer and fireplace on the lot"><input type="checkbox" id="scLotOn"${l.on ? " checked" : ""}${S.playing || !l.things ? " disabled" : ""}> Televisions, computers and fires on</label>`
      + field("Walls", sel("scLotWalls", [["", "Up"], ["cut", "Cut away"], ["down", "Down"]], l.walls || ""))
      + (floors.length > 1 ? field("Stand on", sel("scLotLevel", floors.map(([L], k) => [L, names[k]]).filter(([L]) => L === (info.level || 1) || !(info.bare || []).includes(L)), info.level || 1))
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
  // how far along a line (from o, along d) triangle i of v is met, or null
  function triAt(o, d, v, i) {
    const e1 = [v[i + 3] - v[i], v[i + 4] - v[i + 1], v[i + 5] - v[i + 2]], e2 = [v[i + 6] - v[i], v[i + 7] - v[i + 1], v[i + 8] - v[i + 2]];
    const h = [d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]];
    const a = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2];
    if (Math.abs(a) < 1e-12) return null;
    const s = [o[0] - v[i], o[1] - v[i + 1], o[2] - v[i + 2]], u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / a;
    if (u < 0 || u > 1) return null;
    const q = [s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]];
    const w = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / a;
    return w < 0 || u + w > 1 ? null : (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / a;
  }
  // (1115) what on the lot (or a piece of furniture) could hide someone from the camera, read once: [is a wall, its
  // triangles' corners, the moving part each triangle hangs on]; not glass. Doors as they are shut (1174: the camera
  // inside one was a picture of nothing but door)
  const LOT_SOLID = new WeakMap();
  const lotSolid = st => {
    if (LOT_SOLID.has(st)) return LOT_SOLID.get(st);
    const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer, out = [];
    for (const m of [...(st.body?.parts || []).map(p => p.mesh), ...(st.hair?.more || []).map(p => p.mesh).filter(m => m?.tested)]) {
      if (!m?.pos || !m.tri || m.ground) continue;
      const p = new Float32Array(bytes(m.pos)), t = m.tri32 ? new Uint32Array(bytes(m.tri)) : new Uint16Array(bytes(m.tri)), v = new Float32Array(3 * t.length);
      for (let i = 0; i < t.length; i++) for (let c = 0; c < 3; c++) v[3 * i + c] = p[3 * t[i] + c];
      const rig = m.rig && new Uint8Array(bytes(m.rig.idx));
      const of = m.of && new Int32Array(t.length / 3);   // (1278: which thing on the lot each triangle is part of)
      if (of) for (let j = 0, i = 0; j < m.of.length; j += 2) { of.fill(m.of[j], i, i + m.of[j + 1]); i += m.of[j + 1]; }
      out.push([m.wall ? "wall" : m.roof ? "roof" : m.floor ? "floor" : m.fence ? "fence" : "", v, rig && Uint8Array.from({length: t.length / 3}, (_, i) => rig[4 * t[3 * i]]), of]);
    }
    LOT_SOLID.set(st, out);
    return out;
  };
  // Whether the line from o along d can meet a box [lowest corner, highest] before its end
  const meetsBox = (o, d, [lo, hi]) => {
    let a = 0, b = 1;
    for (let q = 0; q < 3; q++) {
      if (Math.abs(d[q]) < 1e-9) { if (o[q] < lo[q] || o[q] > hi[q]) return false; continue; }
      const s = (lo[q] - o[q]) / d[q], t = (hi[q] - o[q]) / d[q];
      a = Math.max(a, Math.min(s, t)); b = Math.min(b, Math.max(s, t));
      if (a > b) return false;
    }
    return true;
  };
  // Front, Side, Top and Fit on a lot: turned a little (turns: degrees, the first that shows them) where a wall or a plant would be
  // between the camera and who's in view; where one of them stays hidden (1180), that's said, and what by (1278), with the walls offered
  // cut away or down, or a turn that shows them all.
  // all (Fit): a turn that puts one of them in front of another, or shows their backs (1205), counts against it as well
  let wayNote = null, wayFor = "";
  // (1203) said of one view of the lot: gone once the picture's turned, or the walls, the floors shown or the spot change
  const wayView = () => { const l = S.scene.lot || {}, c = cam(); return [l.id, l.walls || "", l.top || 0, l.level || 0, l.at, c.yaw.toFixed(3), c.pitch.toFixed(2)].join("|"); };
  const wayOver = () => { if (wayNote && wayFor !== wayView()) { wayNote.remove(); wayNote = null; } };
  function clearWay(who, turns, all = false) {
    wayNote?.remove(); wayNote = null;
    const pl = lotInfo() && S.view?.places?.[S.room.slot], above = cam().pitch > 60;
    // (1211: from above their head, chest and hips are one line, so a ceiling light hid them all: a hand's reach round the head instead)
    const body = who.map(a => above ? [worldOf(a, "head")].filter(Boolean).flatMap(h => [[0, 0], [0.4, 0], [-0.4, 0], [0, 0.4], [0, -0.4]].map(([x, y]) => [h[0] + x, h[1] + y, h[2]]))
      : ["head", "spine2", "pelvis"].map(b => worldOf(a, b)).filter(Boolean)), pts = body.flat();
    if (!pl || !pts.length) return;
    draw();
    const k = S.view.camera, c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0), top = lotView()?.top ?? 1e9, cut = S.scene.lot.walls || "";
    if (!k) return;
    const inLot = v => { const x = v[0] - (pl.x || 0), y = v[1] - (pl.y || 0); return [c * x + sn * y, -sn * x + c * y, v[2]]; };
    const T = inLot([k.cx + k.px, k.py, k.cz]), P = pts.map(inLot), R = k.dist + 0.5, near = [];
    // (1206: the scene's own pieces of furniture as well, which hide a head or a chest; hips behind a table are how one sits at it)
    const pieces = shownItems().filter(it => it.slot !== undefined).flatMap(it => lotSolid(it.stage).map(([, v]) => {
      const w = new Float32Array(v.length);
      for (let i = 0; i < v.length; i += 3) w.set(inLot(S.view.placed([v[i], v[i + 1], v[i + 2]], it.slot)), i);
      return ["piece", w, null, it.rec?.label || ""];
    }));
    // (1211: a fan's or a windmill's turning parts pass, and a door a Sim stands at is open: where it swings to)
    const sims = lotSims(), gone = new Set(), open = new Map();
    for (const m of S.room.stage.moves || []) {
      const by = m.kind === "door" && atDoor(m, sims);
      if (m.kind !== "door") m.bones.forEach(b => gone.add(b));
      else if (by) {
        const was = lotLife.doors.get(m.n), clip = m.clips[was?.p > 0 ? was.k : swungFrom(m, by)], D = lotClip(clip), o = 7 * (clip.frames - 1) * m.bones.length;
        m.bones.forEach((b, i) => open.set(b, [D.slice(o + 7 * i, o + 7 * i + 4), D.slice(o + 7 * i + 4, o + 7 * i + 7)]));
      }
    }
    const swung = (v, on) => {
      if (!on || !open.size) return v;
      const w = v.slice();
      for (let i = 0; i < v.length; i += 3) { const b = open.get(on[Math.floor(i / 9)]); if (b) w.set(M.add(M.qrot(b[0], [v[i], v[i + 1], v[i + 2]]), b[1]), i); }
      return w;
    };
    for (const [kind, still, on, of] of [...lotSolid(S.room.stage), ...pieces]) {
      const v = swung(still, on);
      if (kind === "roof" && (cut || S.scene.lot.top)) continue;
      const at = [];
      for (let i = 0; i < v.length; i += 9) {
        if (on && gone.has(on[i / 9])) continue;
        if (Math.min(v[i + 2], v[i + 5], v[i + 8]) > top) continue;
        if ([0, 1, 2].every(q => Math.min(v[i + q], v[i + 3 + q], v[i + 6 + q]) < T[q] + R && Math.max(v[i + q], v[i + 3 + q], v[i + 6 + q]) > T[q] - R)) at.push(i);
      }
      for (let j = 0; j < at.length; j += 32) {   // (in small bunches with a box round each: most lines miss most boxes)
        const some = at.slice(j, j + 32), box = [[1e9, 1e9, 1e9], [-1e9, -1e9, -1e9]];
        for (const i of some) for (let q = 0; q < 9; q++) { box[0][q % 3] = Math.min(box[0][q % 3], v[i + q]); box[1][q % 3] = Math.max(box[1][q % 3], v[i + q]); }
        near.push([kind, v, some, box, of]);
      }
    }
    // (1141) which of a wall is drawn, as s3view.js's clip has it: cut away, only what's nearer the camera than the middle of the
    // picture goes, so a wall further back can still hide someone behind it; down, all but its foot
    const drawn = (walls, z, near) => !walls || z <= S3View.WALL_LOW || walls === "cut" && near <= 0.3;
    const over = walls => S.scene.lot.top || walls ? lotTop(walls) ?? 1e9 : 1e9;   // (the height nothing's drawn above, with the walls so)
    // (1234: for Fit, someone whose head and chest show and whose hips a rail or a counter hides is seen well enough)
    const isHips = pts.map(p => !above && body.some(b => b[2] === p)), isHead = pts.map(p => body.some(b => b[0] === p)), worth = isHips.map(h => h && all ? 0.2 : 1);
    const seen = (turn, walls = cut, by = null) => {   // ([how much of them the camera would see, the first of them and the worst hidden counted again; how much of the worst hidden; and of the first])
      const y = k.yaw + turn * deg, ct = Math.cos(k.tilt), F = [ct * Math.sin(y), ct * Math.cos(y), -Math.sin(k.tilt)];
      const O = inLot([k.cx + k.px + k.dist * F[0], k.py + k.dist * F[1], k.cz + k.dist * F[2]]);
      const N = O.map((x, q) => (x - T[q]) / k.dist);   // (towards the camera)
      // (each point and one either side of it as the camera sees them, a head's or a body's width across: a chair's back just beside the middle hid half a face)
      const side = inLot([Math.cos(y) + (pl.x || 0), -Math.sin(y) + (pl.y || 0), 0]);
      const lid = over(walls), bare = walls || S.scene.lot.top, shows = P.map((mid, j) => (above ? [0] : [0, 1, -1]).map(e => mid.map((x, q) => x + e * (isHead[j] ? 0.07 : 0.12) * side[q])).filter(p => {
        const hips = isHips[j];
        const d = p.map((x, q) => x - O[q]), far = 1 - 0.2 / Math.hypot(...d);   // (1212: up to 20 cm in front of them, what they lean on or sit in; it was 7% of the way, 80 cm in a wide picture)
        const hides = (kind, t) => t > 0 && t < far && !(hips && kind === "piece") && O[2] + t * d[2] <= lid && !(kind === "roof" && bare) && (kind !== "wall" || drawn(walls, O[2] + t * d[2], [0, 1, 2].reduce((s, q) => s + (O[q] + t * d[q] - T[q]) * N[q], 0)));
        for (const [kind, v, at, box, of] of near) {
          if (!meetsBox(O, d, box)) continue;
          const i = at.find(i => hides(kind, triAt(O, d, v, i)));
          if (i === undefined) continue;
          by?.push([j, kind === "wall" ? "A wall" : kind === "roof" ? "The roof" : kind === "floor" ? "A floor" : kind === "fence" ? "A fence" : (n => n && n !== "A thing on the lot" ? `“${n}”` : "Something on the lot")(kind === "piece" ? of : lotThing(of?.[i / 9])?.[3])]);
          return false;
        }
        return true;
      }).length / (above ? 1 : 3)), sum = xs => xs.reduce((s, x) => s + x, 0);
      const each = []; let from = 0;
      for (const b of body) if (b.length) { const w = worth.slice(from, from + b.length); each.push(sum(b.map((_, n) => shows[from + n] * w[n])) / sum(w)); from += b.length; } else each.push(1);
      const worst = Math.min(...each);
      return [(sum(shows.map((s, n) => s * worth[n])) / sum(worth) + each[0] + worst) / 3, worst, each[0], each];
    };
    // (their head and chest both within a hand's breadth of the line from the camera to them and through somebody nearer it)
    const behind = (b, a) => {
      const F = [Math.cos(k.tilt) * Math.sin(cam().yaw), Math.cos(k.tilt) * Math.cos(cam().yaw), -Math.sin(k.tilt)], O = [k.cx + k.px + k.dist * F[0], k.py + k.dist * F[1], k.cz + k.dist * F[2]];
      const rest = shown().filter(o => o !== a).map(o => [o, ["head", "spine2", "pelvis"].map(n => worldOf(o, n)).filter(Boolean)]);
      let one = null;
      return b.length > 1 && b.slice(0, 2).every(p => { const d = p.map((x, q) => x - O[q]), l = Math.hypot(...d); return rest.some(([o, r]) => r.some(q => { const e = q.map((x, n) => x - O[n]), t = (e[0] * d[0] + e[1] * d[1] + e[2] * d[2]) / l; return t < l - 0.2 && Math.hypot(...e.map((x, n) => x - t * d[n] / l)) < 0.12; }) && (one = o)); }) ? one : null;
    };
    const apart = turn => {   // (1141: 1 with nobody standing in front of anyone else, down to a half: a turn past a wall that puts one behind another is a last choice)
      const y = k.yaw + turn * deg, sx = Math.cos(y), sy = Math.sin(y), at = body.map(b => b.map(p => [p[0] * sx - p[1] * sy, p[0] * sy + p[1] * sx]));
      return 0.5 + 0.5 * at.flatMap((b, i) => b.map(p => !at.some((o, j) => j !== i && o.some(q => q[1] > p[1] + 0.05 && Math.abs(q[0] - p[0]) < 0.3)))).filter(Boolean).length / pts.length;
    };
    const facing = turn => 0.85 + 0.15 * who.reduce((s, a) => s + Math.cos(k.yaw + turn * deg + (a.rec.place?.turn || 0)), 0) / who.length;   // (1205: their faces before their backs)
    let best = [0, seen(0)[0], 1, 0];
    // (1209: Front and Side turn for the one chosen; somebody beside them behind a wall is only said)
    for (const t of !all && seen(0)[2] > 0.9 ? [] : turns) {
      if (best[1] > 0.9 && best[2] > 0.9 && (!all || !best[0])) break;
      const n = seen(t)[0], m = all ? apart(t) : 1, f = all ? facing(t) : 0;
      if (n * m * (f || 1) > best[1] * best[2] * (best[3] || (all ? facing(0) : 1)) + 0.01) best = [t, n, m, f];
    }
    if (best[0]) { cam().yaw = f3dWrap(cam().yaw + best[0] * deg); draw(); }
    const by = [], now = seen(best[0], cut, by), few = above ? 0.3 : 0.6, nameOf = a => a.rec.name || "a Sim";
    if (now[1] > few) {   // (1206: nothing on the lot in the way, but one of them stands in a post or a column, or behind somebody else)
      const chest = body.map((b, i) => [b[above ? 0 : 1], who[i]]).filter(([p]) => p).slice(0, all ? 99 : 1).map(([p, a]) => [inLot(p), a]);
      const boxed = ([p]) => [[1, 0], [-1, 0], [0, 1], [0, -1]].every(([x, y]) => near.some(([kind, v, at]) => kind !== "piece" && at.some(i => { const t = triAt(p, [x, y, 0], v, i); return t > 0 && t < 0.35; })));
      const inside = chest.filter(boxed).map(([, a]) => nameOf(a)), front = new Map();
      if (!inside.length && !above) body.forEach((b, i) => { const o = behind(b, who[i]); if (o) front.set(o, [...(front.get(o) || []), nameOf(who[i])]); });
      const say = inside.length ? `Something on the lot is round ${andList(inside)}: move the scene.`
        : front.size ? `${andList([...front].map(([o, xs]) => `${nameOf(o)} is in the way of ${andList(xs)}`))}: turn the picture.` : "";
      if (say) { wayNote = toast(say, false, 8000, {one: "lotway"}); wayFor = wayView(); }
      return;
    }
    // (1239, 1278) who is hidden, and by what most of all
    const causes = new Map(); let from = 0;
    body.forEach((b, i) => {
      const mine = by.filter(([j]) => j >= from && j < from + b.length && !(isHips[j] && all)).map(([, what]) => what), most = mine.sort((x, y) => mine.filter(w => w === y).length - mine.filter(w => w === x).length)[0];
      from += b.length;
      if (now[3][i] <= few && most) causes.set(most, [...(causes.get(most) || []), nameOf(who[i])]);
    });
    const said = causes.size > 2 ? `Things on the lot are in the way of ${andList([...causes.values()].flat())}` : andList([...causes].map(([what, xs], i) => `${i && !what.startsWith("“") ? what[0].toLowerCase() + what.slice(1) : what} is in the way of ${andList(xs)}`));
    // (the walls are what hides them; or a turn shows them all, which Front and Side leave to the player while the one chosen is clear; or the walls are most of it)
    const less = {"": ["cut", "down"], cut: ["down"]}[cut] || [], round = all || above ? null : turns.find(t => t !== best[0] && seen(t)[1] > few) ?? null;
    const help = less.find(w => seen(best[0], w)[1] > few) || round === null && less.find(w => turns.some(t => seen(t, w)[1] > few) || seen(best[0], w)[0] > now[0] + 0.15) || "";
    wayNote = toast(`${said || "Something on the lot is in the way"}${help || round !== null ? "." : ": move the scene, or turn the picture."}`, false, 8000, {one: "lotway",
      ...(!help && round !== null ? {action: {label: "Turn to see everyone", run: () => { if (S.open && wayView() === wayFor) { cam().yaw = f3dWrap(cam().yaw + (round - best[0]) * deg); draw(); sideAndTop(); } }}} : help ? {action: {label: help === "cut" ? "Cut the walls away" : "Take the walls down", run: async () => { if (S.open && S.scene.lot && (S.scene.lot.walls || "") === cut) { await change(["bg"], () => { S.scene.lot = {...S.scene.lot, walls: help}; }); render(); clearWay(who, turns, all); sideAndTop(); } }}} : {})});
    wayFor = wayView();
  }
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
        const d = triAt(o, dr, v, i);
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
  // (1112) once a scene, as it opens: a piece taken off the lot at the height it stands at there. 8.77 and earlier measured from
  // a floor that could be too low upstairs (1 Tesla Court's by 1.6 m), and kept that with the piece
  const lotLifted = new WeakSet();
  function lotLift() {
    const off = lotInfo()?.off;
    if (!lotInfo() || lotLifted.has(S.scene)) return;
    lotLifted.add(S.scene);
    S.scene.items.forEach((it, k) => {
      const m = LOT_MODEL.exec(it.model || ""), z = m && +m[1] === S.scene.lot.id ? Math.round(off?.[m[2]] * 1000) : NaN;
      if (!(Math.abs(z) < 1e6) || Math.abs(z - (m[3] === "m" ? -1 : 1) * +m[4]) <= 5) return;
      it.model = `lot_${m[1]}_${m[2]}_${z < 0 ? "m" : "p"}${Math.abs(z)}`;
      if (S.items[k]) { S.items[k].stage = null; S.items[k].err = ""; }
    });
  }
  async function lotMove(want, words, near = false) {   // the scene's lot with a new spot or floor, and what was taken off it along
    const was = lotInfo();
    busy(words);
    S.lotNear = near;
    try {
      await change(["bg", "sims"], async () => {
        const lot = S.scene.lot, room = S.room;
        S.scene.lot = {...lot, ...want}; await loadRoom();
        if (!S.room && room) { S.scene.lot = lot; S.room = room; return; }   // (1179: one that couldn't be drawn: the lot as it was, and the lists with it)
        lotCarry(was, lotInfo());
      });
    } finally { busy(""); }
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
  // (inside a change of "items" and "bg") the thing on the lot as a piece of the scene's, where it stood, or null
  async function lotPiece(n) {
    const t = lotThing(n), l = S.scene.lot;
    if (!t || !l) return null;
    const c = Math.cos(l.turn || 0), s = Math.sin(l.turn || 0), dz = Math.round(t[6] * 1000);
    const it = await newItem(t[2] || "thing", `lot_${l.id}_${n}_${dz < 0 ? "m" : "p"}${Math.min(999999, Math.abs(dz))}`);
    if (!it) return null;
    Object.assign(it.rec.place, {x: c * t[4] - s * t[5], y: s * t[4] + c * t[5], turn: t[7] + (l.turn || 0)});
    S.scene.lot = {...l, gone: [...new Set([...(l.gone || []), n])]};
    return it;
  }
  async function lotTake(n) {
    if (!lotThing(n) || !S.scene.lot) return;
    let it = null;
    if (!await change(["items", "bg"], async () => { it = await lotPiece(n); })) return;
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
    const si0 = selSims(), ii0 = selItems();
    if (!si0.length && !ii0.length) {   // (8.37) a thing on the lot that's selected: taken off it, as Take it off does
      const n = S.lotSel, t = lotThing(n);
      if (!t) return;
      await lotDrop(n);
      const mine = S.done.at(-1);
      if (S.scene.lot?.gone?.includes(n)) toast(`Removed ${t[3] || "it"} from the lot.`, false, 8000, {action: {label: "Undo", run: () => { if (S.open && S.done.at(-1) === mine) step(true); }}});
      return;
    }
    // (8.37) Lock keeps a Sim or piece from being removed too: said, and the rest go
    const locked = [...si0.filter(i => simRec(i)?.locked).map(i => simRec(i)?.name || who(i)), ...ii0.filter(k => S.scene.items[k]?.locked).map(k => S.scene.items[k]?.label || "a piece")];
    const lockedSims = si0.some(i => simRec(i)?.locked), it = locked.length > 1 || lockedSims ? "them" : "it";
    const si = si0.filter(i => !simRec(i)?.locked), ii = ii0.filter(k => !S.scene.items[k]?.locked);
    if (!si.length && !ii.length) return toast(`${andList(locked)} ${locked.length > 1 ? "are" : "is"} locked: unlock ${it} under In the scene to remove ${it}.`);
    const names = [...si.map(i => simRec(i)?.name || who(i)), ...ii.map(k => S.scene.items[k]?.label || "a piece")];
    if (!await change(["sims", "bg"], () => {
      S.scene.sims = S.scene.sims.filter((_, i) => !si.includes(i)); S.actors = S.actors.filter((_, i) => !si.includes(i));
      if (capsOf().some(c => c.who && !S.scene.sims.some(x => x.guid === c.who))) S.scene.captions = capsOf().map(c => c.who && !S.scene.sims.some(x => x.guid === c.who) ? {...c, who: ""} : c);
      dropItems((r, k) => ii.includes(k));
      S.scene.sims.forEach((r, k) => { if (r.with && !S.scene.sims.some(x => x.guid === r.with)) { r.with = ""; r.stance = ""; S.actors[k].pending = null; } });
    })) return;
    S.sel = [];
    const mine = S.done.at(-1);   // (8.35) said, with Undo for this step only; the focus on the picture
    toast(`Removed ${andList(names)}.${locked.length ? ` ${andList(locked)} ${locked.length > 1 ? "are" : "is"} locked, so stayed.` : ""}`, false, 8000, {action: {label: "Undo", run: () => { if (S.open && S.done.at(-1) === mine) step(true); }}});
    $("#scCv")?.focus({preventScroll: true});
    await refresh();
  }

