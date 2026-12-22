/* Sims 2 Tracker Studio: our own dances (0.40; made again, and more of them, in 8.47). Each is a run of beats that adds up to 4, 6 or 8 seconds,
   so it goes round without a pause; Scene puts them on the timeline as poses to change by hand (scene/moves.js).
   A beat says where the whole body is, in an adult's metres and degrees, from how the Sim stands; pose() scales it to them:
     hip [right, forward, up]: the hips carried; yaw: the whole body turned (left is above 0); pelvis [turn, tilt]: the hips alone;
     chest [turn, forward, side]: the back; head [turn, nod, tilt];
     R, L: a foot {x: out, y: forward, up, yaw: toes out, heel: raised, on the ball of the foot, toe: raised, on the heel};
     r, l: a hand {o: from "sh" own shoulder, "C" chest, "P" hips or "H" head, x: out, y: forward, z: up, e: [out, forward, up] the way the elbow
       goes, palm: the way it faces, [out, forward, up]}; both: the same for both arms;
     s: how long until the next beat; flow: passed through without stopping.
   "Out" is away from the body on that arm's or leg's own side, so one number does for both. A planted foot is never left in the air: the hips come
   down until the legs reach. Knees bend over the toes, and a hand carries on the line of its forearm. */
"use strict";
(() => {
  const deg = Math.PI / 180;
  const LIST = [["floss", "Floss"], ["macarena", "Macarena steps"], ["ymca", "YMCA"], ["robot", "The Robot"], ["twist", "The Twist"], ["disco", "Disco points"],
    ["running", "Running man"], ["charleston", "Charleston"], ["moonwalk", "Moonwalk on the spot"], ["sprinkler", "The Sprinkler"], ["cabbage", "Cabbage patch"],
    ["wave", "Arm wave"], ["roof", "Raise the roof"], ["stepclap", "Step and clap"], ["cancan", "Can-can kicks"], ["headbang", "Headbanging"], ["chicken", "Chicken dance"]];
  const h = (o, x, y, z, e = [0.5, -0.3, -0.5], palm = null) => ({o, x, y, z, e, palm});
  const DOWN = [0.4, -0.5, -0.5], WIDE = [1, 0, 0.1], IN = [-1, 0, 0], FRONT = [0, 1, 0], UP = [0, 0, 1], FLOOR = [0, 0, -1];
  const ONHIP = h("P", 0.19, 0.03, 0.12, [1, -0.5, 0.1], IN), LOOSE = h("P", 0.3, 0.06, -0.06, DOWN, IN);
  const other = b => {   // (a beat done the other way round)
    const flip = v => v && v.map((x, k) => k === 0 || k === 2 ? -x : x), out = {...b, R: b.L, L: b.R, r: b.l, l: b.r};
    if (b.hip) out.hip = [-b.hip[0], b.hip[1], b.hip[2]];
    if (b.yaw) out.yaw = -b.yaw;
    if (b.pelvis) out.pelvis = b.pelvis.map(x => -x);
    if (b.chest) out.chest = flip(b.chest);
    if (b.head) out.head = flip(b.head);
    return out;
  };
  const bothWays = bs => [...bs, ...bs.map(other)], every = (s, bs) => bs.map(b => ({s, ...b}));
  const MAKE = {
    // both arms straight, swung to one side, the far one crossing in front of the hips, then behind; the hips the other way
    floss() {
      const R = {x: 0.05}, L = {x: 0.05};
      const side = back => ({R, L, hip: [-0.12, 0, -0.04], pelvis: [0, 6], chest: [0, 4, -4], r: h("P", 0.47, back ? 0.14 : -0.1, 0.0, DOWN, IN), l: h("P", -0.3, back ? -0.22 : 0.24, 0.0, DOWN, IN)});
      const a = side(false), b = other(side(false)), c = side(true), d = other(side(true));
      return every(0.25, [a, b, c, d, a, b, c, d, a, b, c, d, a, b, c, d]);
    },
    // arms out in front one by one, palms up, to the other shoulder, behind the head, across the hips, on the bottom; three hip swings and a hop
    macarena() {
      const feet = {R: {x: 0.03}, L: {x: 0.03}}, fwd = palm => h("sh", 0.0, 0.5, -0.06, [0.4, 0, -0.8], palm);
      const steps = [["r", fwd(FLOOR)], ["l", fwd(FLOOR)], ["r", fwd(UP)], ["l", fwd(UP)], ["r", h("C", -0.17, 0.17, 0.08, [0.6, 0.5, -0.7], IN)], ["l", h("C", -0.17, 0.2, 0.03, [0.6, 0.6, -0.7], IN)],
        ["r", h("H", 0.1, -0.08, 0.02, [0.6, 0.6, 0.5], FRONT)], ["l", h("H", 0.1, -0.08, 0.02, [0.6, 0.6, 0.5], FRONT)], ["r", h("P", -0.12, 0.17, 0.1, [0.9, 0.2, -0.2], IN)], ["l", h("P", -0.12, 0.2, 0.05, [0.9, 0.2, -0.2], IN)],
        ["r", h("P", 0.13, -0.17, 0.0, [1, -0.6, 0.2], FRONT)], ["l", h("P", 0.13, -0.17, 0.0, [1, -0.6, 0.2], FRONT)]];
      const have = {r: LOOSE, l: LOOSE}, out = steps.map(([sd, to], k) => { have[sd] = to; return {...feet, ...have, hip: [k % 2 ? 0.05 : -0.05, 0, -0.03], pelvis: [0, k % 2 ? -4 : 4], [k % 2 ? "L" : "R"]: {x: 0.03, heel: 14}}; });
      const last = {...feet, ...have};
      for (const s of [1, -1, 1]) out.push({...last, hip: [0.11 * s, 0, -0.06], pelvis: [0, -7 * s], chest: [0, 6, 4 * s]});
      out.push({...last, hip: [0, 0, -0.1], chest: [0, 10, 0], s: 0.25}, {R: {x: 0.03, up: 0.09, heel: 25}, L: {x: 0.03, up: 0.09, heel: 25}, hip: [0, 0, 0.08], r: LOOSE, l: LOOSE, s: 0.25});
      return every(0.5, out);
    },
    // Y: arms up and out. M: fingertips on the shoulders, elbows high. C: both arms curved to the Sim's left. A: hands together above the head
    ymca() {
      const feet = {R: {x: 0.06}, L: {x: 0.06}};
      const Y = {both: h("sh", 0.34, 0.03, 0.42, WIDE, IN), head: [0, -8, 0]}, Mm = {both: h("sh", 0.07, 0.07, 0.1, [0.6, 0.3, 0.3], FLOOR)};
      const Cc = {r: h("sh", -0.2, 0.08, 0.44, [0.5, 0.4, 0.5], FLOOR), l: h("sh", 0.34, 0.12, -0.24, [0.7, 0, -0.6], UP), chest: [0, 0, 8], hip: [0.05, 0, -0.03]};
      const A = {both: h("H", 0.03, 0.03, 0.3, [1, 0, 0.1], IN), head: [0, -4, 0]};
      const low = p => ({...feet, ...p, hip: [p.hip?.[0] || 0, 0, -0.06], s: 0.25}), high = p => ({...feet, hip: [0, 0, -0.01], ...p, R: {x: 0.06, heel: 12}, L: {x: 0.06, heel: 12}, s: 0.25});
      return [Y, Mm, Cc, A].flatMap(p => [high(p), low(p), high(p), low(p)]);
    },
    // each part snaps round on its own and stops dead (a beat and the same again just before the next)
    robot() {
      const feet = {R: {x: 0.04}, L: {x: 0.04}}, up = h("sh", 0.12, 0.2, 0.2, [0.8, 0.1, -0.5], IN), out = h("sh", 0.1, 0.36, -0.2, [0.5, -0.3, -0.8], IN), low = h("sh", 0.14, 0.16, -0.38, [0.6, -0.4, -0.3], IN);
      const at = [{r: up, l: low, head: [0, 0, 0]}, {r: up, l: low, head: [40, 0, 0]}, {r: up, l: low, head: [40, 0, 0], chest: [25, 0, 0]}, {r: out, l: up, head: [0, 0, 0], chest: [25, 0, 0]},
        {r: out, l: up, chest: [-25, 0, 0], head: [-40, 0, 0]}, {r: low, l: up, chest: [-25, 0, 0], head: [-40, 0, 0], hip: [0.05, 0, -0.03]}, {r: out, l: out, chest: [0, 22, 0], head: [0, 20, 0]}, {r: out, l: out, head: [0, 0, 12]}];
      return at.flatMap(p => [{...feet, ...p, s: 0.35}, {...feet, ...p, s: 0.15}]);
    },
    // on the balls of both feet, the heels and hips swung one way and the arms and chest the other, sinking and rising
    twist() {
      const to = (s, down) => ({hip: [0, 0, -0.07 - down], R: {x: 0.03, yaw: -34 * s, heel: 20}, L: {x: 0.03, yaw: 34 * s, heel: 20}, pelvis: [26 * s, 0], chest: [-24 * s, 6, 0], head: [6 * s, 0, 0],
        r: h("sh", 0.12 - 0.1 * s, 0.24 - 0.1 * s, -0.16, [0.7, -0.5, -0.4], IN), l: h("sh", 0.12 + 0.1 * s, 0.24 + 0.1 * s, -0.16, [0.7, -0.5, -0.4], IN)});
      return every(0.25, [0, 0, 0.03, 0.06, 0.1, 0.14, 0.17, 0.17, 0.17, 0.14, 0.1, 0.07, 0.04, 0.02, 0, 0].map((d, k) => to(k % 2 ? -1 : 1, d)));
    },
    // one arm up and out, then down across the other hip, the other hand on its hip; four of those, then the other side
    disco() {
      const up = {hip: [0.09, 0, -0.03], pelvis: [0, -7], chest: [-14, 0, 5], head: [-22, -12, 0], R: {x: 0.08}, L: {x: 0.08, heel: 26, yaw: 12}, r: h("sh", 0.32, 0.08, 0.42, WIDE, FRONT), l: ONHIP};
      const down = {hip: [-0.07, 0, -0.07], pelvis: [0, 6], chest: [18, 10, -4], head: [16, 12, 0], R: {x: 0.08, heel: 20, yaw: 6}, L: {x: 0.08}, r: h("P", -0.2, 0.26, 0.06, [0.5, 0.2, -0.8], IN), l: ONHIP};
      return every(0.375, bothWays([up, down, up, down, up, down, up, down]));
    },
    // a knee up on each hop, then that foot down in front as the other slides back
    running() {
      const lift = {hip: [-0.04, 0, -0.03], chest: [0, 6, 0], R: {y: 0.14, up: 0.3, heel: 28}, L: {y: -0.02}, both: h("sh", 0.07, 0.12, -0.2, [0.6, -0.8, -0.3], IN)};
      const apart = {hip: [0, 0, -0.12], chest: [0, 10, 0], R: {y: 0.2}, L: {y: -0.24, heel: 38}, both: h("sh", 0.05, 0.36, -0.14, [0.6, -0.2, -0.7], IN)};
      const one = bothWays([lift, apart]);
      return every(0.25, [...one, ...one, ...one, ...one]);
    },
    // step, kick in front, step back, touch behind, the arms swung against the legs and the heels turned out
    charleston() {
      const arms = s => ({r: h("sh", 0.16, 0.12 - 0.3 * s, -0.36 + 0.1 * Math.abs(s), [0.8, -0.2, -0.4], IN), l: h("sh", 0.16, 0.12 + 0.3 * s, -0.36 + 0.1 * Math.abs(s), [0.8, -0.2, -0.4], IN)});
      const kick = {hip: [-0.05, 0.02, -0.04], chest: [8, -4, 0], L: {yaw: 14}, R: {y: 0.42, up: 0.34, heel: 10}, ...arms(0.9)}, back = {hip: [0, -0.02, -0.07], chest: [0, 6, 0], L: {yaw: -8, heel: 12}, R: {y: -0.06, yaw: 14}, ...arms(0)};
      const touch = {hip: [0.05, 0, -0.1], chest: [-8, 14, 0], R: {yaw: 14}, L: {y: -0.36, heel: 44}, ...arms(-0.9)}, close = {hip: [0, 0, -0.05], chest: [0, 6, 0], R: {yaw: -8, heel: 12}, L: {yaw: 10}, ...arms(0)};
      return every(0.25, [...bothWays([kick, back, touch, close]), ...bothWays([kick, back, touch, close])]);
    },
    // the flat foot slides from the front to the back as the other, up on its ball, comes from the back to the front; then the heels change over
    moonwalk() {
      const arm = v => ({r: h("sh", 0.05, 0.02 + 0.13 * v, -0.5, [0.3, -0.9, -0.3], IN), l: h("sh", 0.05, 0.02 - 0.13 * v, -0.5, [0.3, -0.9, -0.3], IN)});
      const at = (y, heel, v, s, flow) => ({s, ...(flow ? {flow} : {}), hip: [0.02 * v, 0, -0.07], chest: [5 * v, 5, 0], head: [-3 * v, 4 + 3 * Math.abs(v), 0], R: {y, heel: heel[0]}, L: {y: -y, heel: heel[1]}, ...arm(-v)});
      const step = [at(0.16, [0, 44], -1, 0.2), at(0, [0, 40], 0, 0.2, true), at(-0.16, [3, 40], 1, 0.1)], one = bothWays(step);
      return [...one, ...one, ...one, ...one];
    },
    // a hand behind the head and the other arm straight out, the whole body round in jerks, then swept back
    sprinkler() {
      const at = (yaw, dip) => ({hip: [0, 0, -0.04 - dip], R: {x: 0.1}, L: {x: 0.1}, pelvis: [yaw * 0.35, 0], chest: [yaw * 0.65, 2, 0], head: [yaw * 0.1, 0, 0], r: h("sh", 0.05, 0.54, 0.04, [0.5, 0, -0.8], FLOOR), l: h("H", 0.1, -0.08, 0.02, [0.6, 0.6, 0.5], FRONT)});
      return [...[52, 36, 20, 4, -12, -28, -44].flatMap(y => [{...at(y, 0), s: 0.12}, {...at(y - 3, 0.03), s: 0.33}]), {...at(-46, 0), s: 0.3}, {...at(10, 0.05), s: 0.55, flow: true}].map((b, k, l) => k === l.length - 1 ? {...b, s: Math.round((4 - l.slice(0, -1).reduce((t, x) => t + x.s, 0)) * 100) / 100} : b);
    },
    // both fists together, round in a flat circle in front, the hips going round the other way
    cabbage() {
      return Array.from({length: 24}, (_, k) => {
        const a = k * 60 * deg, c = Math.cos(a), s = Math.sin(a), x = 0.17 * c, y = 0.3 + 0.11 * s;
        return {s: 1 / 6, flow: true, hip: [-0.07 * c, -0.04 * s, -0.08 + 0.02 * s], chest: [-9 * c, 6 + 5 * s, 0], head: [-6 * c, 0, 0], R: {x: 0.07}, L: {x: 0.07}, r: h("C", x + 0.045, y, 0.0, [0.8, -0.2, -0.4], IN), l: h("C", -x + 0.045, y, 0.0, [0.8, -0.2, -0.4], IN)};
      });
    },
    // a ripple from one hand along both arms to the other, and back
    wave() {
      const up = (p, n) => Math.max(0, 1 - Math.abs(p - n) / 1.4), n = 24;
      return Array.from({length: n}, (_, k) => {
        const t = k / n * 2, p = (t < 1 ? t : 2 - t) * 7 - 0.5, arm = (hand, elbow, sh) => h("sh", 0.5, 0.05, -0.04 + 0.2 * up(p, hand) - 0.05 * up(p, elbow) + 0.05 * up(p, sh), [0.4, 0, 1.6 * up(p, elbow) - 0.7], FLOOR);
        return {s: 4 / n, flow: true, hip: [(p - 3) * 0.018, 0, -0.04], chest: [0, 0, (up(p, 2) - up(p, 4)) * -5], head: [(3 - p) * -9, 0, 0], R: {x: 0.06}, L: {x: 0.06}, r: arm(0, 1, 2), l: arm(6, 5, 4)};
      });
    },
    // palms flat to the sky, pushed up twice to each side
    roof() {
      const low = x => ({hip: [x, 0, -0.1], chest: [0, 6, 0], R: {x: 0.08}, L: {x: 0.08}, both: h("sh", 0.14, 0.12, 0.08, [0.9, 0, -0.6], UP)});
      const high = x => ({hip: [x, 0, -0.02], chest: [0, -2, 0], head: [0, -12, 0], R: {x: 0.08, heel: x > 0 ? 4 : 22}, L: {x: 0.08, heel: x > 0 ? 22 : 4}, both: h("sh", 0.1, 0.12, 0.42, [0.9, 0.1, 0], UP)});
      const one = [0.07, 0.07, -0.07, -0.07].flatMap(x => [low(x), high(x)]);
      return every(0.25, [...one, ...one]);
    },
    // a step to the side, the other foot brought to it with a clap, and back
    stepclap() {
      const open = {hip: [0, 0, -0.08], R: {x: 0.16}, L: {x: 0.16}, both: h("sh", 0.24, 0.24, -0.2, [0.8, -0.2, -0.5], IN)};
      const going = {hip: [0.08, 0, -0.03], pelvis: [0, -4], R: {x: 0.16}, L: {x: 0.02, up: 0.07, heel: 24}, both: h("sh", 0.12, 0.3, -0.1, [0.8, -0.1, -0.5], IN)};
      const clap = {hip: [0.13, 0, -0.06], pelvis: [0, -6], chest: [-6, 5, 4], head: [-10, 0, 6], R: {x: 0.16}, L: {x: -0.13, y: 0.02, heel: 30, yaw: 10}, r: h("C", 0.02, 0.32, 0.04, [0.8, -0.1, -0.5], IN), l: h("C", 0.02, 0.32, 0.04, [0.8, -0.1, -0.5], IN)};
      const off = {hip: [0.07, 0, -0.03], R: {x: 0.16}, L: {x: 0.04, up: 0.06, heel: 20}, both: h("sh", 0.2, 0.26, -0.16, [0.8, -0.2, -0.5], IN)};
      const one = bothWays([open, going, clap, off]);
      return every(0.25, [...one, ...one]);
    },
    // hop with a knee up, hop, kick high, hop; then the other leg
    cancan() {
      const stand = {hip: [0, 0, -0.05], R: {heel: 14}, L: {heel: 14}, both: ONHIP}, knee = {hip: [-0.04, 0, 0], chest: [0, -3, 0], L: {heel: 16}, R: {y: 0.2, up: 0.44, heel: 40}, both: ONHIP};
      const kick = {hip: [-0.05, 0.03, 0], pelvis: [0, 0], chest: [0, -8, 0], head: [0, -6, 0], L: {heel: 12}, R: {y: 0.7, up: 0.72, heel: 24}, both: ONHIP};
      const one = bothWays([knee, stand, kick, stand]);
      return every(0.25, [...one, ...one]);
    },
    // feet apart, knees bent, the back and head thrown down and up, fists at the chest
    headbang() {
      const feet = {R: {x: 0.14, yaw: 12}, L: {x: 0.14, yaw: 12}}, fists = h("sh", 0.12, 0.3, -0.16, [0.8, -0.3, -0.5], IN);
      const down = t => ({...feet, hip: [0, -0.07, -0.13], chest: [t, 34, 0], head: [t, 36, 0], both: fists}), up = t => ({...feet, hip: [0, 0, -0.07], chest: [t, 4, 0], head: [t, -18, 0], both: fists});
      return every(0.25, [0, 0, 0, 0, 14, -14, 14, -14].flatMap(t => [down(t), up(t)]));
    },
    // beaks, wings, tail feathers and claps, four of each
    chicken() {
      const feet = {R: {x: 0.05, yaw: 10}, L: {x: 0.05, yaw: 10}};
      const beak = o => ({...feet, hip: [0, 0, -0.03 - 0.03 * o], both: h("sh", 0.04, 0.2 + 0.05 * o, 0.0, [0.8, -0.1, -0.6], FRONT)});
      const wing = o => ({...feet, hip: [0, 0, -0.04 - 0.02 * o], both: h("sh", -0.01, 0.09, -0.12, [1, -0.1, o ? 0.7 : -0.9], IN)});
      const tail = s => ({...feet, hip: [0.08 * s, -0.08, -0.2], pelvis: [0, -8 * s], chest: [0, 16, 3 * s], both: h("sh", -0.01, 0.12, -0.14, [1, -0.1, -0.3], IN)});
      const clap = o => ({...feet, hip: [0, 0, -0.03], both: h("C", o ? 0.17 : 0.02, 0.3, 0.06, [0.8, -0.1, -0.5], IN)});
      return every(0.25, [beak(1), beak(0), beak(1), beak(0), wing(1), wing(0), wing(1), wing(0), tail(1), tail(-1), tail(1), tail(-1), clap(1), clap(0), clap(1), clap(0)]);
    },
  };
  const beats = key => Object.hasOwn(MAKE, key) ? MAKE[key]() : null;
  const length = bs => Math.round(bs.reduce((t, b) => t + b.s, 0) * 100) / 100;
  // one beat as a skeleton, from the Sim as they stand (base, not changed); M: s3math's S3
  function pose(M, base, b) {
    const sk = M.copySk(base), W0 = M.world(base), at = n => sk.at[n], was = n => W0[at(n)].t, {add, sub, scale} = M, side = [1, 0, 0], ahead = [0, 1, 0], z = [0, 0, 1];
    if (["pelvis", "root_trans", "l_foot", "r_foot"].some(n => at(n) === undefined)) return null;
    const k = Math.max(0.35, Math.min(1.2, (was("pelvis")[2] - was("l_foot")[2]) / 1.05)), turnZ = (v, a) => M.qrot(M.axisQ(z, a * deg), v);
    const hip = (b.hip || [0, 0, 0]).map(x => x * k), root = at("root_trans"), t0 = sk.t[root].slice(), body = at("root_rot") ?? root;
    if (b.yaw) M.turnWorld(sk, body, z, b.yaw * deg);
    const [pt = 0, tilt = 0] = b.pelvis || [];
    M.turnWorld(sk, at("pelvis"), ahead, tilt * deg); M.turnWorld(sk, at("pelvis"), z, pt * deg);
    const [ct = 0, fwd = 0, lean = 0] = b.chest || [], back = ["spine0", "spine1", "spine2"].filter(n => at(n) !== undefined);
    for (const n of back) { M.turnWorld(sk, at(n), side, -fwd * deg / back.length); M.turnWorld(sk, at(n), ahead, lean * deg / back.length); M.turnWorld(sk, at(n), z, ct * deg / back.length); }
    // the feet: each turned on its ball or heel and put down (or held up); the hips let down until both legs reach
    const feet = {}, limbs = {l: ["l_thigh", "l_calf", "l_foot"], r: ["r_thigh", "r_calf", "r_foot"]};
    for (const sd of ["l", "r"]) {
      const f = b[sd.toUpperCase()] || {}, s = sd === "l" ? -1 : 1, F = was(sd + "_foot"), T = at(sd + "_toe") !== undefined ? was(sd + "_toe") : add(F, [0, 0.13 * k, -0.07 * k]);
      const pitch = M.axisQ(side, ((f.toe || 0) - (f.heel || 0)) * deg), yaw = M.axisQ(z, -s * (f.yaw || 0) * deg), q = M.qmul(yaw, pitch), ball = add(T, [s * (f.x || 0) * k, (f.y || 0) * k, (f.up || 0) * k]);
      feet[sd] = {q, yaw, spot: add(ball, M.qrot(q, sub(F, T))), way: M.qrot(yaw, ahead), planted: !f.up, long: [0, 1].reduce((t, j) => t + M.len(sub(was(limbs[sd][j + 1]), was(limbs[sd][j]))), 0)};
    }
    const carry = down => { sk.t[root] = add(t0, [hip[0], hip[1], hip[2] - down]); };
    let down = 0;
    for (carry(0); down < 0.4 * k; down += 0.01 * k) {
      const W = M.world(sk);
      if (["l", "r"].every(sd => !feet[sd].planted || M.len(sub(feet[sd].spot, W[at(sd + "_thigh")].t)) <= feet[sd].long * 0.992)) break;
      carry(down + 0.01 * k);
    }
    for (const sd of ["l", "r"]) {
      const f = feet[sd], H = M.world(sk)[at(sd + "_thigh")].t;
      M.reach(sk, ...limbs[sd], f.spot, add(H, add(scale(f.way, k), [0, 0, -0.1 * k])));
      M.keepTurn(sk, at(sd + "_foot"), M.qmul(f.q, W0[at(sd + "_foot")].q));
      if (at(sd + "_toe") !== undefined && f.planted) M.keepTurn(sk, at(sd + "_toe"), M.qmul(f.yaw, W0[at(sd + "_toe")].q));
    }
    if (b.head && at("head") !== undefined) {
      const [turn = 0, nod = 0, roll = 0] = b.head, parts = at("neck") !== undefined ? [["neck", 0.4], ["head", 0.6]] : [["head", 1]];
      for (const [n, w] of parts) { M.turnWorld(sk, at(n), side, -nod * w * deg); M.turnWorld(sk, at(n), ahead, roll * w * deg); M.turnWorld(sk, at(n), z, turn * w * deg); }
    }
    // the arms, from the shoulder, chest, hips or head as they are now, turned with the chest or the hips
    const turned = n => at(n) === undefined ? [0, 0, 0, 1] : M.qmul(M.world(sk)[at(n)].q, M.conj(W0[at(n)].q));
    const qC = turned("spine2"), qP = turned("pelvis"), qH = turned("head");
    for (const sd of ["l", "r"]) {
      const a = b[sd] || b.both, s = sd === "l" ? -1 : 1, names = [sd + "_upperarm", sd + "_forearm", sd + "_hand"];
      if (!a || names.some(n => at(n) === undefined)) continue;
      const W = M.world(sk), sh = W[at(names[0])].t, from = {sh, C: W[at("spine2") ?? at("pelvis")].t, P: W[at("pelvis")].t, H: W[at("head") ?? at("pelvis")].t}[a.o], q = a.o === "P" ? qP : a.o === "H" ? qH : qC;
      const own = ([x, y, up]) => [s * x, y, up];
      M.reach(sk, ...names, add(from, M.qrot(q, scale(own([a.x, a.y, a.z]), k))), add(sh, M.qrot(qC, scale(own(a.e), k))));
      const hand = at(names[2]);
      sk.q[hand] = base.q[hand].slice();   // (carrying on the line of the forearm, as it does standing)
      if (a.palm) palm(M, sk, sd, M.qrot(qC, own(a.palm)));
    }
    return sk;
  }
  // the hand turned about the forearm until its palm faces `way`, as far as a wrist goes
  function palm(M, sk, sd, way) {
    const [w, hd, i0, p0] = ["_wrist", "_hand", "_index0", "_pinky0"].map(n => sk.at[sd + n]);
    if ([hd, i0, p0].some(x => x === undefined)) return;
    const W = M.world(sk), {sub, unit, dot, cross, scale} = M, turner = w ?? hd, E = W[sk.at[sd + "_forearm"]].t, line = unit(sub(W[hd].t, E)), flat = v => sub(v, scale(line, dot(v, line)));
    const across = sub(W[i0].t, W[p0].t), along = sub(scale(M.add(W[i0].t, W[p0].t), 0.5), W[hd].t), face = flat(scale(cross(along, across), sd === "l" ? 1 : -1)), want = flat(way);
    if (M.len(face) < 1e-4 || M.len(want) < 0.25) return;
    const a = unit(face), b = unit(want), ang = Math.atan2(dot(cross(a, b), line), dot(a, b));
    M.turnWorld(sk, turner, line, Math.max(-78 * deg, Math.min(78 * deg, ang)));
  }
  window.StudioDances = {LIST, beats, pose, length};
})();
