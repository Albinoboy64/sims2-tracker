/* Sims 2 Tracker Studio: "Dance as the game does" (Studio 1.05, plan A). The game's own dance choosers, move by
   move, as the research decoded them from the game's behaviour files (TS2Anthropometry notes dance_chooser_r14.md
   and list_d_seats_dances_shy.md, data dance_chooser.json; EXACT there unless a comment says otherwise). This file
   only decides which clip plays next; scene.js plays them, fading each into the next as Part 2's rule does.
   Every random draw comes from a seeded source, so the same dance with the same seed always picks the same moves
   (the checks rely on it). Scene gives each press of Dance a new seed, so each dance is a new mix, as in the game;
   game dances aren't recorded or saved.
   Clip names are the game's, lower case, without "_anim". A move is {a: name, b?: name (a partner dance's second
   half), mirror?: true, ends?: true (the dance is over after it)}. */
(() => {
  // a seeded random source (mulberry32): rand(n) gives 0 to n - 1, as the game's Random Number primitive does
  function source(seed) {
    let s = seed >>> 0;
    const next = () => {
      s = (s + 0x6D2B79F5) >>> 0;
      let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    return {next, rand: n => Math.floor(next() * n), coin: () => next() < 0.5};
  }
  // a seed from any text (FNV-1a): a Sim's id, so each Sim has their own draws
  const seedOf = text => { let h = 0x811C9DC5; for (const c of String(text)) { h ^= c.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return h; };

  // ---- dance skill (the hidden "Token - Dance Skill", 0 to 10; a Sim without it counts as 0). Each move adds one
  // experience, and the level goes up at these totals (global BCON 0x150)
  const LEVEL_AT = [0, 5, 15, 30, 55, 70, 100, 150, 250, 500, 750];
  const levelOf = xp => { let l = 0; while (l < 10 && xp >= LEVEL_AT[l + 1]) l++; return l; };
  const band = level => level > 6 ? "skilled" : level > 2 ? "mid" : "novice";   // (BCON 0x2004 [2, 6, 10])

  // ---- the shy check (global 0x0277, controller 0x1004): the most extreme of Nice, Active, Playful, Outgoing and
  // Neat (the furthest from 500 on the save's 0-1000 scale; a tie settled by a coin flip, in that order), and that is
  // Outgoing on the low side, 400 or more from 500 (Outgoing 0 or 1 point), and the Sim isn't a child. personality:
  // {nice, active, playful, outgoing, neat} in points (0-10, as the tracker reads them: the save's value / 100); none
  // (a photo Sim, or a Sim the tracker has no personality for) is never shy.
  function shy(personality, isChild, rnd) {
    if (!personality || isChild) return false;
    const order = ["nice", "active", "playful", "outgoing", "neat"];
    if (order.some(k => typeof personality[k] !== "number")) return false;
    let best = null, far = -1;
    for (const k of order) {
      const v = personality[k] * 100, d = Math.abs(v - 500);
      if (d > far || (d === far && rnd.coin())) { far = d; best = k; }
    }
    return best === "outgoing" && personality.outgoing * 100 <= 500 && far >= 400;
  }

  // ---- solo rave (controller 0x7F83855C; STR# 0x81 slot pose*29 + type*7 + r + 1)
  const RV = "a-solodance-rave-";
  const RAVE = {
    A: {high: ["dif-posabodyroll", "dif-posauprockstep"], medium: ["med-posahipsshake"], low: ["beg-posaweightshift", "beg-posasteptouch", "beg-posaheadbob"], to: {B: "trans-posa2b", C: "trans-posa2c"}},
    B: {high: ["dif-posbbodyroll", "dif-posbbdancepose", "dif-posbhandflowcenter", "dif-posbhandflowup", "dif-posbhandflowfootslide", "dif-posbleanuprockstep"],
        medium: ["med-posbhipsshake", "med-posbhopstep", "med-posbkickturn"], low: ["beg-posbweightshift", "beg-posbheadbob", "beg-posbsteptouch"], to: {A: "trans-posb2a", C: "trans-posb2c"}},
    C: {high: ["dif-poschandflowfoothop"], medium: ["med-poschandsabove", "med-poschandspump"], low: ["beg-poscweightshift", "beg-poscheadbob", "beg-poscsteptouch"], to: {A: "trans-posc2a", B: "trans-posc2b"}}};
  // (med-posbhalfturn, slot 40, is never reached: B's medium count is 3)
  const SHY = ["a-dance-shy-loophandroll", "a-dance-shy-loopstep", "a-dance-shy-loopstepside", "a-dance-shy-loopswaybounce", "a-dance-shy-looptwistarms", "a-dance-shy-looptwistbounce"];
  const SPECIAL = {A: {turn: RV + "turn-posa-cw90", step: RV + "tile2tile-posa-slidestep"}, B: {turn: RV + "turn-posb-cw90", step: RV + "tile2tile-posb-spinstep"}};
  // the type roll (DanceGlobals, BCON 0x2002 [_, 50, 65, 75, 100]): r = rand(100) below 50, 65, 75 or else
  function typeRoll(rnd, b, transitions = true) {
    const r = rnd.rand(100);
    if (r < 50) return b === "skilled" ? "high" : b === "mid" ? "medium" : "low";
    if (r < 65) return b === "novice" ? "low" : "medium";
    if (r < 75 || !transitions) return "low";   // (couples rave has no transitions: that roll becomes low)
    return "transition";
  }
  // a normal move from a pose's table, with the repeat rule: the same move as the last is drawn again in the same
  // type, and a type with one clip becomes low first; an empty type falls back high to medium to low
  function normal(table, pose, type, st, rnd) {
    let list = table[type];
    if (!list?.length) list = table[type === "high" ? "medium" : "low"]?.length ? table[type === "high" ? "medium" : "low"] : table.low;
    let k = rnd.rand(list.length);
    if (`${pose}|${list[k]}` === st.last) {
      if (list.length <= 1) list = table.low;
      for (let n = 0; n < 50 && `${pose}|${list[k = rnd.rand(list.length)]}` === st.last; n++);
    }
    st.last = `${pose}|${list[k]}`;
    return list[k];
  }
  // ctx (each move): {around: [8 counts of other Sims dancing the same dance within 2 tiles, by direction from where
  // the Sim faces, clockwise: 0 ahead, 2 right, 4 behind, 6 left], cardinal: facing one of the room's four ways,
  // outgoing: points or null}
  function rave(opts) {
    const rnd = source(opts.seed), st = {pose: "A", last: "", xp: LEVEL_AT[opts.skill] || 0, ending: false};
    const isShy = shy(opts.personality, opts.isChild, source(opts.seed ^ 0x5A5A));
    const move = ctx => {
      st.xp++;   // (Dance - Add Skill, first at every move)
      if (isShy) return {a: SHY[rnd.rand(6)]};   // (every move, uniform; no repeat rule, no skill, never a special)
      const sp = special(ctx);
      if (sp) return sp;
      const b = band(levelOf(st.xp)), type = typeRoll(rnd, b);
      if (type === "transition") {   // (a change of pose: one of the other two, 50/50; the last move isn't changed)
        const poses = ["A", "B", "C"];
        let t; do { t = poses[rnd.rand(3)]; } while (t === st.pose);
        const name = RAVE[st.pose].to[t];
        st.pose = t;
        return {a: RV + name};
      }
      return {a: RV + normal(RAVE[st.pose], st.pose, type, st, rnd)};
    };
    // specials (controller 0x1002): teens and older, pose A or B; rand(100) plus 10 unless Outgoing is above 9 points
    // must be above 0; then a direction d = rand(8), which fails at 0 or where no one dances. 2: turn right; 6: the
    // same turn mirrored; 4: towards the side with more (a tie turns left); 1, 3: a step to the right tile, 5, 7: to
    // the left, only facing one of the room's four ways with no one on that side (a failed step is a normal move)
    const special = ctx => {
      if (opts.isChild || !SPECIAL[st.pose] || !ctx?.around) return null;
      if (rnd.rand(100) + ((ctx.outgoing ?? 5) > 9 ? 0 : 10) <= 0) return null;
      const d = rnd.rand(8), A = ctx.around;
      if (d === 0 || !A[d]) return null;
      const c = SPECIAL[st.pose];
      if (d === 2) return {a: c.turn, special: "turn"};
      if (d === 6) return {a: c.turn, mirror: true, special: "turn"};
      if (d === 4) return A[2] > A[6] ? {a: c.turn, special: "turn"} : {a: c.turn, mirror: true, special: "turn"};
      const right = d === 1 || d === 3;
      if (!ctx.cardinal || A[right ? 2 : 6] || (right ? ctx.blockedRight : ctx.blockedLeft)) return null;
      return right ? {a: c.step, special: "step"} : {a: c.step, mirror: true, special: "step"};
    };
    return {
      first: () => [],   // (no intro clip: the first move plays at once, from pose A)
      next: move,
      // the end: after the move playing, back to pose A (from A, nothing). mark(): the pose now, so a Stop that drops
      // a move already picked ends from the pose before it (end(mark) with that pose)
      mark: () => st.pose,
      end: (from = st.pose) => (st.ending = true, from === "A" || !RAVE[from] ? [] : [{a: RV + RAVE[from].to.A, ends: true}]),
      level: () => levelOf(st.xp), shy: isShy};
  }

  // ---- couples rave (0x7F0AC21E): pose A only, both Sims the same move (the leader's slot k, the partner k + 29)
  const CR = {high: ["backbend", "bdanceturn", "ravearms", "toprockkick", "fluidarmpattern"], medium: ["leanroll", "leanshoulders", "kneedance", "shimmydown"],
              low: ["dropmove", "headbob", "shouldershake", "steptouch"]};
  const crName = (type, mv, h) => `a2a-couplesdance-rave-${type === "high" ? "dif" : type === "medium" ? "med" : "beg"}-sim${h}-posa${mv}`;
  function couples(opts) {
    const rnd = source(opts.seed), st = {last: "", xp: LEVEL_AT[opts.skill] || 0};
    return {
      // (the social "Dance Together" starts it: both play the join's start, then its accept; INFERRED order)
      first: () => [{a: "a2a-couplesdance-rave-join-sima-start", b: "a2a-couplesdance-rave-join-simb-start"},
                    {a: "a2a-couplesdance-rave-join-sima-accept", b: "a2a-couplesdance-rave-join-simb-accept"}],
      next: () => {
        st.xp++;
        const type = typeRoll(rnd, band(levelOf(st.xp)), false);
        const table = {high: CR.high, medium: CR.medium, low: CR.low};
        const mv = normal(table, "A", type, st, rnd);
        const t = CR.high.includes(mv) ? "high" : CR.medium.includes(mv) ? "medium" : "low";
        return {a: crName(t, mv, "a"), b: crName(t, mv, "b")};
      },
      end: () => [],   // (no outro: Stop Dancing Together only waits)
      level: () => levelOf(st.xp)};
  }

  // ---- goofy (Nightlife, 0x7F7FAC79): k = rand(6) + 1, spin-fall turned into punch-kick 65% of the time; no skill
  // effect and no repeat rule; in and out through its own transition clip
  const GF = "a-solodance-goofy-";
  function goofy(opts) {
    const rnd = source(opts.seed), moves = ["spinfall", "punchkick", "pointyhands", "kicktoside", "bootyturn", "baseloop"];
    return {
      first: () => [{a: GF + "trans"}],
      next: () => { let k = rnd.rand(6); if (k === 0 && rnd.rand(100) < 65) k = 1; return {a: GF + moves[k]}; },
      end: () => [{a: GF + "trans", ends: true}]};
  }

  // ---- slap dance (0x7F51E5EA): everyone dancing it does the same move (one draw for the group, rand % 7 over four
  // loops and three turns, each turn followed by a snap), each in their own variant by dance skill, after a check for
  // a mess-up by level. opts.group: the seed the whole group shares
  const SL = "a-slapdance-";
  const SLAP_VARIANT = [[100, 0, 0], [90, 10, 0], [80, 20, 0], [60, 40, 0], [40, 50, 10], [30, 55, 15], [20, 60, 20], [0, 50, 50], [0, 40, 60], [0, 20, 80], [0, 0, 100]];
  const SLAP_MESS = [40, 35, 25, 10, 5, 4, 3, 2, 1, 0, 0];
  function slap(opts) {
    const shared = source(opts.group ?? opts.seed), own = source(opts.seed), level = opts.skill || 0;
    return {
      first: () => [{a: SL + "start"}],
      next: () => {
        const m = shared.rand(7);   // (drawn by everyone alike, so the group keeps the same move)
        if (own.rand(100) < SLAP_MESS[level]) { const r = own.rand(100); return {a: SL + (r <= 33 ? "confusedloopa" : r <= 67 ? "confusedloopb" : "confusedloopc")}; }
        if (m >= 4) return {a: SL + ["turn180", "turnright", "turnleft"][m - 4]};
        const [L, M] = SLAP_VARIANT[level], r = own.rand(100);   // (low if r <= L, else medium if r - L <= M, else high)
        return {a: SL + "loop" + "abcd"[m] + "-" + (r <= L ? "low" : r - L <= M ? "med" : "high")};
      },
      end: () => [{a: SL + "stop", ends: true}],
      lockstep: true};   // (the group waits for everyone's move before the next: the game syncs them)
  }

  // ---- the fire dance (Island Stories' fire sticks, 0x7FDF0AEF): its own skill, 0 to 3 (experience under 100, 200,
  // 300, or more). Lit: rand(101) over burn, a fail and the three loops (the last loop takes the extra 1/101), and a
  // burn ends it; unlit: no burn, rand(the rest's total)
  const FIRE = [[50, 45, 5, 0, 0], [20, 20, 55, 5, 0], [5, 10, 40, 40, 5], [0, 0, 33, 33, 34]];
  const FD = "a-firedance-";
  function fire(opts) {
    const rnd = source(opts.seed), t = FIRE[Math.max(0, Math.min(3, opts.skill || 0))], lit = !!opts.lit;
    return {
      first: () => lit ? [{a: FD + "perform-sim-start"}, {a: FD + "ignite"}] : [{a: FD + "perform-sim-start"}],
      next: () => {
        const w = lit ? t : [0, ...t.slice(1)], total = lit ? 101 : w.reduce((x, y) => x + y, 0);
        let r = rnd.rand(total), k = 0;
        while (k < 4 && r >= w[k]) { r -= w[k]; k++; }
        if (lit) return k === 0 ? {a: FD + "burn", ends: true} : k === 1 ? {a: FD + "teach-ee-fail"} : {a: FD + "perform-npc-loop" + (k - 1)};
        return k === 1 ? {a: FD + "learningsim-fail"} : {a: FD + "perform-sim-loop" + (k - 1)};
      },
      end: () => [{a: FD + (lit ? "perform-stop" : "learningsim-stop"), ends: true}]};
  }

  // ---- poplocking's performer (Free Time's break dance, 0x7F4BB457): its own skill 0 to 3; the loop from rand(100)
  // against the loop weights, then a second roll against the fail share picks the failing or the successful version;
  // no intro or outro
  const POP = [[50, 100, 0, 0], [20, 85, 15, 0], [5, 40, 45, 15], [0, 30, 30, 40]];
  function poplocking(opts) {
    const rnd = source(opts.seed), t = POP[Math.max(0, Math.min(3, opts.skill || 0))];
    return {
      first: () => [],
      next: () => {
        let r = rnd.rand(100), k = 1;
        while (k < 3 && r >= t[k]) { r -= t[k]; k++; }
        return {a: `a2a-poplocking-dancer-${rnd.rand(100) < t[0] ? "failure" : "successful"}-loop${k}`};
      },
      end: () => []};
  }

  // ---- streaking's hula (social 0x7F01EC29, "Streak - Play Dance Anim"): one of six clips at random every time,
  // with no repeat rule
  const HULA = ["a-dance-hula", "a-solodance-rave-dif-posabodyroll", "a2a-couplesdance-rave-med-sima-posaleanshoulders", "a2a-couplesdance-rave-med-sima-posashimmydown",
                "a2a-couplesdance-rave-join-sima-start", "a2a-couplesdance-rave-join-simb-start"];
  function hula(opts) {
    const rnd = source(opts.seed);
    return {first: () => [], next: () => ({a: HULA[rnd.rand(6)]}), end: () => []};
  }

  // ---- the hobby practice poses (Free Time, "Hobby - Practice Pose"): start, one loop (rand(4): 25%, 25%, then 50%
  // for the third), stop, and it's over
  const PP = "a-signatureidle-hobby-dance-practiceposes-";
  function practice(opts) {
    const rnd = source(opts.seed);
    let done = false;
    return {
      first: () => [{a: PP + "start"}],
      next: () => { if (done) return null; done = true; const k = rnd.rand(4); return {a: PP + "loop" + Math.min(3, k + 1)}; },
      end: () => [{a: PP + "stop", ends: true}],
      once: true};   // (the stop follows the one loop by itself)
  }

  // ---- the slow dances. Nightlife's (0x7F0A964E; also its close dance): only the leader plans, each cycle: in the
  // slow state, a close dance asked for goes close half the time; else a turn 25% (always the clockwise quarter
  // turn), else a step 33% (none in the close state: a loop instead), else for skill under 4 a step on the foot 40%,
  // which ends the dance, else a loop (rand(5) at skill 10, rand(4) under 4, a coin flip between the two otherwise;
  // loop 5 is the spin; the close state has one loop). Apartment Life's ("Dance... / Classic", 0x7FA6C56A, same-age
  // pairs only): the loop drawn first (spin 30%, dip kiss 21%, loops 1-4 12.25% each), then a turn 35%, else a step
  // 25%, else under skill 4 a step on the foot 40%, else the loop drawn.
  const SD = "a2a-slowdance-", CD = "a2a-closedance-";
  const both = (pre, rest) => ({a: `${pre}sima-${rest}`, b: `${pre}simb-${rest}`});
  function slow(opts) {
    const rnd = source(opts.seed), level = opts.skill || 0, al = opts.family === "classic";
    let state = "slow";
    const wantClose = opts.family === "close";
    return {
      first: () => [both(SD, "dancestart")],
      next: () => {
        if (al) {
          const r = rnd.rand(10000) / 100;
          const loop = r < 30 ? "loop5" : r < 51 ? "dip" : "loop" + (1 + Math.min(3, Math.floor((r - 51) / 12.25)));
          if (rnd.rand(100) < 35) return both(SD, "turn90cw");
          if (rnd.rand(100) < 25) return both(SD, "stepnorth");
          if (level < 4 && rnd.rand(100) < 40) return {...both(SD, "steponfoot"), ends: true};
          return loop === "dip" ? {a: SD + "dipkiss-loop-dipper", b: SD + "dipkiss-loop-dippee"} : both(SD, loop);
        }
        if (state === "slow" && wantClose && rnd.rand(100) < 50) { state = "close"; return {a: SD + "transtoclosedance-sima", b: SD + "transtoclosedance-simb"}; }
        if (rnd.rand(100) < 25) return both(state === "close" ? CD : SD, "turn90cw");
        if (rnd.rand(100) < 33 && state === "slow") return both(SD, "stepnorth");
        if (level < 4 && rnd.rand(100) < 40) return state === "slow" ? {...both(SD, "steponfoot"), ends: true} : both(CD, "loop1");
        if (state === "close") return both(CD, "loop1");
        const k = level >= 10 ? rnd.rand(5) : level < 4 ? rnd.rand(4) : rnd.coin() ? rnd.rand(5) : rnd.rand(4);
        return both(SD, "loop" + (k + 1));
      },
      mark: () => state,   // (as rave's: a dropped change to the close dance doesn't choose the ending)
      end: (from = state) => [from === "close" ? {a: CD + "simsa-endgood", b: CD + "simsb-endgood", ends: true} : {...both(SD, "endgood"), ends: true}]};
  }

  // the families offered, in the order the menu lists them. pair: two Sims (the first selected leads); skill: which
  // skill the setting is ("dance" 0-10, "own" 0-3 for the fire dance's and poplocking's own); same: the same age only
  const FAMILIES = [
    {key: "rave", label: "Rave", make: rave, skill: "dance"},
    {key: "goofy", label: "Goofy dance", make: goofy},
    {key: "slap", label: "Slap dance", make: slap, skill: "dance"},
    {key: "fire", label: "Fire dance, sticks unlit", make: o => fire({...o, lit: false}), skill: "own"},
    {key: "firelit", label: "Fire dance, sticks lit", make: o => fire({...o, lit: true}), skill: "own"},
    {key: "pop", label: "Poplocking", make: poplocking, skill: "own"},
    {key: "hula", label: "Streaking's hula", make: hula},
    {key: "practice", label: "Hobby practice poses", make: practice},
    {key: "couples", label: "Couples rave", make: couples, skill: "dance", pair: true},
    {key: "slow", label: "Slow dance", make: o => slow({...o, family: "slow"}), skill: "dance", pair: true},
    {key: "close", label: "Close dance", make: o => slow({...o, family: "close"}), skill: "dance", pair: true},
    {key: "classic", label: "Classic dance (Apartment Life)", make: o => slow({...o, family: "classic"}), skill: "dance", pair: true, same: true}];
  const family = key => FAMILIES.find(f => f.key === key) || null;
  // every clip a family can play (for the checks: none of the clips the game never picks)
  function clipsOf(key) {
    const f = family(key), out = new Set();
    if (!f) return out;
    for (let s = 1; s <= 40; s++) for (const skill of [0, 3, 7, 10]) {
      const c = f.make({seed: s * 7919, group: 3, skill: f.skill === "own" ? Math.min(3, skill) : skill, personality: s % 2 ? {nice: 5, active: 5, playful: 5, outgoing: 0, neat: 5} : null});
      const add = m => { if (m) { out.add(m.a); if (m.b) out.add(m.b); } };
      c.first().forEach(add);
      for (let k = 0; k < 120; k++) add(c.next({around: [0, 2, 1, 1, 1, 1, 1, 1], cardinal: true, outgoing: 5}));
      c.end().forEach(add);
    }
    return out;
  }
  // the clips the game never picks (list D: no trace of their names in any behaviour file), kept out of this mode
  const NEVER = /a-dance-inplace-|a-dance-shy-trans|couplesdance-shy-join|med-posbhalfturn|switchplaces/;
  window.GameDance = {FAMILIES, family, source, seedOf, shy, levelOf, band, LEVEL_AT, clipsOf, NEVER};
})();
