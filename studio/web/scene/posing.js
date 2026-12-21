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
    if (deep && (limbOf(a, n) || n === "pelvis")) {   // (Alt or the wheel: nearer or further away, up the screen is further)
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
  function place() { placeHandles(); gizmo(); lotMark(); selMarks(); }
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
        if (!dragStart(["s" + k], "ptr")) return;
        let last = [e.clientX, e.clientY], went = 0;
        // (a long press without moving pins a hand or foot, as P does)
        if (e.pointerType !== "mouse") h.dataset.touched = String(Date.now());
        const press = LIMBS[h.dataset.handle] && e.pointerType !== "mouse" ? setTimeout(() => { if (went < 6) { h.onpointermove = null; dragEnd(); togglePin(x, h.dataset.handle); } }, 650) : 0;
        h.onpointermove = ev => {
          if (dragStep?.kind !== "ptr") { h.onpointermove = null; return; }   // (8.37: Esc put the drag back)
          const dx = ev.clientX - last[0], dy = ev.clientY - last[1]; last = [ev.clientX, ev.clientY]; went += Math.abs(dx) + Math.abs(dy);
          if (went >= 6) clearTimeout(press);
          const f = ev.shiftKey ? 0.25 : 1;   // (8.37, item 46: Shift is finer; Alt or the wheel, nearer or further away)
          moveHandle(x, h.dataset.handle, dx * f, dy * f, ev.altKey);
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
      // (G10) posing without a mouse: Tab to a handle, then the arrow keys (Shift for finer steps); one step of
      // Undo for each run of key presses
      h.onkeydown = e => {
        if ((e.key === "p" || e.key === "P") && LIMBS[h.dataset.handle] && !e.ctrlKey && !e.altKey && !e.metaKey) {
          e.preventDefault(); e.stopPropagation(); return togglePin(act(selSims()[0]), h.dataset.handle);
        }
        const d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
        if (!d || e.ctrlKey || e.altKey || e.metaKey) return;
        e.preventDefault(); e.stopPropagation();
        const k = selSims()[0], x = act(k), n = e.shiftKey ? 2 : 6;   // (8.37, item 46: Shift is finer)
        if (pts === "joints" && S.joint !== h.dataset.handle) { S.joint = h.dataset.handle; S.rtab = "pose"; right(); }
        if (dragStep?.kind !== "key:" + k && !dragStart(["s" + k], "key:" + k)) return;
        moveHandle(x, h.dataset.handle, d[0] * n, d[1] * n, false);
        clearTimeout(keyStepT); keyStepT = setTimeout(dragEnd, 700);
      };
      h.onfocus = () => { const p = $("#scHint"); if (p) p.textContent = `${h.getAttribute("aria-label")}. With the keyboard: the arrow keys, Shift for finer steps${LIMBS[h.dataset.handle] ? ", P to pin it" : ""}; Tab goes to the next point.`; };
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
      const [px, py] = at(e), dx = px - gz.last[0], dy = py - gz.last[1], fine = e.shiftKey ? 0.25 : 1, {a, i} = gz;   // (8.37, item 46: Shift is finer; Alt turns in 15° steps)
      gz.last = [px, py];
      if (!a.sk || a.sk.at[S.joint] !== i) return;
      if (gz.ring === "ball") {
        M.turnWorld(a.sk, i, gz.ax.d, gz.sx * dx * 0.5 * deg * fine); M.turnWorld(a.sk, i, gz.ax.r, gz.sy * dy * 0.5 * deg * fine);
      } else {
        if (gz.mode === "spin") { const an = Math.atan2(py - gz.ax.at.y, px - gz.ax.at.x); gz.total += gz.sign * M.wrap(an - gz.prev) * fine; gz.prev = an; }
        else gz.total += (dx * gz.dir[0] + dy * gz.dir[1]) / gz.perRad * fine;
        const ang = e.altKey ? Math.round(gz.total / (15 * deg)) * 15 * deg : gz.total;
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

