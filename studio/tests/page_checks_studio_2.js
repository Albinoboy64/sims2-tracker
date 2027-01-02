/* Sims 2 Tracker Studio: more checks for its page parts, run by tests/test_studio_page.py in a page of their own
   (StudioPage.test_studio_page_2). These are the inside of run() only: the test puts them after page_checks_studio.js's own
   helpers (check, until, eq, ok, q, qa, sceneOpen, closeScene) and its first check. Stage 8 of the master plan (8.58). */
    const S8 = () => StudioScene.state, K8 = () => StudioScene.kit;
    const file8 = (el, name, type, bytes) => { const dt = new DataTransfer(); dt.items.add(new File([bytes], name, {type})); el.files = dt.files; el.dispatchEvent(new Event("change", {bubbles: true})); };
    const wav8 = secs => {
      const n = Math.round(8000 * secs), d = new DataView(new ArrayBuffer(44 + 2 * n)), w = (o, s) => [...s].forEach((c, i) => d.setUint8(o + i, c.charCodeAt(0)));
      w(0, "RIFF"); d.setUint32(4, 36 + 2 * n, true); w(8, "WAVEfmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
      d.setUint32(24, 8000, true); d.setUint32(28, 16000, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); w(36, "data"); d.setUint32(40, 2 * n, true);
      for (let i = 0; i < n; i++) d.setInt16(44 + 2 * i, 9000 * Math.sin(i / 5), true);
      return d.buffer;
    };
    const visible8 = el => !!el && el.offsetParent !== null;
    const press8 = (root, re) => { const b = qa(root + " button").find(x => re.test(x.textContent.trim())); if (!b) throw new Error("no button like " + re); b.click(); return b; };

    await check("plan 129: a Sim upstairs has their shadow on the floor they stand on, and a wall hides it", async () => {
      await Studio.scene({}); await until(() => sceneOpen() && window.S3View, "Scene");   // (loads the 3D view)
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const quad = (pts, nor) => ({n: 4, pos: b64(new Float32Array(pts.flat())), nor: b64(new Float32Array([nor, nor, nor, nor].flat())), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2]))});
      const flat = (z, r) => quad([[-r, -r, z], [r, -r, z], [r, r, z], [-r, r, z]], [0, 0, 1]);
      const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:120px;height:120px;opacity:0;pointer-events:none"}));
      const real = f3dTex;
      f3dTex = () => Promise.resolve({w: 1, h: 1, rgba: new Uint8Array([255, 255, 255, 255])});
      let view, on = true;
      try {
        // a lot with ground and one floor 3 m up; someone standing on it, drawn as a flat square at their waist
        const lot = {label: "Lot", room: true, body: {parts: [{tex: "g", mesh: {...flat(0, 6), ground: true}}, {tex: "f", mesh: {...flat(3, 2), floor: true}}]}, hair: null};
        const who = {body: {mesh: flat(1, 0.4), tex: "who"}};
        const places = [{x: 0, y: 0, z: 0, turn: 0}, {x: 0, y: 0, z: 3, turn: 0}];
        view = S3View(cv, [lot, who], {size: [120, 120], backdrop: () => [[0, "#000"], [1, "#000"]], places, shadows: () => on, frame: {s: 0.25, cx: 0, cz: 2}});
        await new Promise((r, no) => { view.whole().then(r); setTimeout(() => no(new Error("the view never had its pictures")), 6000); });
        const look = () => { view.draw(0, -0.7, 1, 0, [0, 0]); const px = new Uint8Array(120 * 120 * 4); view.gl.readPixels(0, 0, 120, 120, view.gl.RGBA, view.gl.UNSIGNED_BYTE, px); return px; };
        const darker = () => { on = true; const a = look(); on = false; const b = look(); let n = 0; for (let i = 0; i < a.length; i += 4) if (b[i] - a[i] > 8) n++; return n; };
        const up = darker();
        ok(up > 5, `the shadow of someone on the upper floor shows on it (${up} points darker)`);
        places[1].z = 0;   // (under the floor now, on the ground: seen from above, the floor hides the shadow)
        const below = darker();
        eq(below, 0, "a shadow on the ground under that floor doesn't show through it");
      } finally { f3dTex = real; view?.close?.(); cv.remove(); await closeScene(); }
    });

    await check("sunken hot tubs: the floor and the ground are left out under one, where it stands, and nothing else is", async () => {
      await Studio.scene({}); await until(() => sceneOpen() && window.S3View, "Scene");
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const flat = (z, r) => ({n: 4, pos: b64(new Float32Array([-r, -r, z, r, -r, z, r, r, z, -r, r, z])), nor: b64(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1])), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2]))});
      const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:120px;height:120px;opacity:0;pointer-events:none"}));
      const real = f3dTex;
      f3dTex = () => Promise.resolve({w: 1, h: 1, rgba: new Uint8Array([255, 255, 255, 255])});
      let view, hidden = false, gaps = null;
      try {
        // the ground, a terrace's floor 0.75 m over it, and a tub on that: drawn here as only a small square down in its basin
        const lot = {label: "Lot", room: true, body: {parts: [{tex: "g", mesh: {...flat(0, 8), ground: true}}, {tex: "f", mesh: {...flat(0.75, 8), floor: true}}]}, hair: null};
        const tub = {body: {mesh: flat(-1, 0.1), tex: "t"}, holes: [[0, 0, 0, 0, -0.49, -0.49, 2.49, 2.49]]};
        const places = [{x: 0, y: 0, z: 0, turn: 0}, {x: 1, y: 0, z: 0.75, turn: Math.PI / 2}];
        const open = async (stages, at) => { view?.close(); const c2 = cv.cloneNode(false); document.body.appendChild(Object.assign(c2, {className: "holes8"}));
          view = S3View(c2, stages, {size: [120, 120], backdrop: () => [[0, "#000"], [1, "#000"]], places: at, shadows: () => false, hidden: k => k === 1 && hidden, gaps: () => gaps, frame: {s: 0.2, cx: 0, cz: 0.75}});
          await new Promise((r, no) => { view.whole().then(r); setTimeout(() => no(new Error("the view never had its pictures")), 6000); }); };
        const lit = (x, y, z = 0.75) => { view.draw(0, -80 * Math.PI / 180, 1, 0, [0, 0]); const p = view.project([x, y, z], 0), px = new Uint8Array(4), k = 120 / view.gl.canvas.clientWidth;
          view.gl.readPixels(Math.round(p.x * k), Math.round(120 - p.y * k), 1, 1, view.gl.RGBA, view.gl.UNSIGNED_BYTE, px); return px[0] > 20; };
        await open([lot, tub], places);
        // turned a quarter: its own (1, 1) is at (1 - 1, 0 + 1), and it covers x -1.49 to 1.49, y -0.49 to 2.49
        eq([lit(0, 1), lit(-0.9, 1.6), lit(0.9, 0.1)], [false, false, false], "open under it, the ground below the terrace too");
        eq([lit(1.8, 1), lit(0, -0.9), lit(-1.8, 1)], [true, true, true], "the floor round it still there");
        places[1].x = 3; eq([lit(0, 1), lit(2, 1)], [true, false], "the opening goes with it as it's moved");
        hidden = true; eq(lit(2, 1), true, "hidden, the floor is whole"); gaps = [[tub.holes, places[1]]]; eq(lit(2, 1), false, "hidden with Sims in it: still open (1822)"); gaps = null; hidden = false;
        // (1592) a deck round the basin: ground lower than it stays under it, so a slope shows no opening; level with it, it's left out
        places[1].x = 1; tub.holes[0].push(0.42); await open([lot, tub], places);
        eq([lit(0, 1), lit(1.3, 1), lit(0, 2.35), lit(-1.3, 1)], [false, true, true, true], "the ground below the terrace, under the deck");
        places[1].z = 0; await open([{...lot, body: {parts: lot.body.parts.slice(0, 1)}}, tub], places); eq([lit(0, 1, 0), lit(1.3, 1, 0)], [false, false], "on the ground itself: open to the edge");
        // the lot's own tub: the opening comes with the lot, and turns with it
        await open([{...lot, holes: [[0, 0, 0.75, 0, -0.49, -0.49, 2.49, 2.49]]}], [{x: 0, y: 0, z: 0, turn: 0}]);
        eq([lit(1, 1), lit(-1, -1)], [false, true], "a lot's own");
        await open([lot], [{x: 0, y: 0, z: 0, turn: 0}]); eq([lit(1, 1), lit(-1, -1)], [true, true], "no tub, no opening");
      } finally { f3dTex = real; view?.close?.(); cv.remove(); qa(".holes8").forEach(c => c.remove()); await closeScene(); }
    });

    await check("a piece's own movements: its shapes move its points and the light on them, and a tub's water in use takes the still water's place", async () => {
      await Studio.scene({}); await until(() => sceneOpen() && window.S3View, "Scene");
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:120px;height:120px;opacity:0;pointer-events:none"}));
      const real = f3dTex;
      f3dTex = t => Promise.resolve({w: 1, h: 1, rgba: new Uint8Array(t === "still" ? [255, 0, 0, 255] : t === "bubbly" ? [0, 255, 0, 255] : [200, 200, 200, 255])});
      let view;
      try {
        // squares facing the camera, each with one dent: 1 m to the right, and turned away from the light
        const four = v => Array.from({length: 4}, () => v).flat();
        const square = (x, more) => ({n: 4, pos: b64(new Float32Array([x - 0.4, 0, -0.4, x + 0.4, 0, -0.4, x + 0.4, 0, 0.4, x - 0.4, 0, 0.4])), nor: b64(new Float32Array(four([0, 1, 0]))), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2])), ...more});
        const morph = (group, name, n) => ({names: ["", name], groups: ["", group], idx: b64(new Uint8Array(four([1, 0, 0, 0]))), d: b64(new Float32Array(four([1, 0, 0, ...Array(9).fill(0)]))), ...(n ? {n: b64(new Float32Array(four([0, -3, -3, ...Array(9).fill(0)])))} : {})});
        const seat = {body: {parts: [{tex: "s", mesh: square(-1, {morph: morph("chairlivingindents", "slot_0_indent", true)})}]}, hair: null};
        const tub = {body: {parts: []}, hair: {more: [{tex: "still", mesh: square(0, {solid: 0, when: "idle", morph: morph("blend_waterripple", "ripple1")})}, {tex: "bubbly", mesh: square(0, {solid: 0, when: "used", morph: morph("blend_waterripple", "ripple1")})}]}};
        view = S3View(cv, [seat, tub], {size: [120, 120], backdrop: () => [[0, "#000"], [1, "#000"]], places: [{x: 0, y: 0, z: 0, turn: 0}, {x: 0, y: 0, z: 0, turn: 0}], shadows: () => false, frame: {s: 0.4, cx: 0, cz: 0}});
        await new Promise((r, no) => { view.whole().then(r); setTimeout(() => no(new Error("the view never had its pictures")), 6000); });
        const at = (x, z = 0) => { view.draw(0, 0, 1, 0, [0, 0]); const p = view.project([x, 0, z], 0), px = new Uint8Array(4), k = 120 / view.gl.canvas.clientWidth;
          view.gl.readPixels(Math.round(p.x * k), Math.round(120 - p.y * k), 1, 1, view.gl.RGBA, view.gl.UNSIGNED_BYTE, px); return [...px.slice(0, 3)]; };
        const bright = at(-1)[0]; ok(bright > 60, "the seat, lit: " + bright);
        ok(at(0)[0] > 40 && at(0)[1] < 20, "nobody in the tub: its still water, " + at(0));
        view.used.add(1); ok(at(0)[1] > 40 && at(0)[0] < 20, "someone in it: the bubbling water instead, " + at(0));
        view.used.delete(1); ok(at(0)[0] > 40, "and back");
        view.express({ripple1: 1}, 1); ok(at(0)[0] < 20 && at(1)[0] > 40, "its water moved"); eq(at(-1)[0], bright, "and nothing else"); view.express({}, 1);
        { view.express({slot_0_indent: 0.3}, 0); const x = at(-0.35)[0]; ok(x > 20 && Math.abs(x - bright) > 10, `the seat's points moved and it's lit differently: ${x} from ${bright}`); ok(at(-1.3)[0] < 20, "gone from where its edge was"); }
        view.express({}, 0); eq(at(-1)[0], bright, "up again, as it was");
      } finally { f3dTex = real; view?.close?.(); cv.remove(); await closeScene(); }
    });

    await check("plan 136: skin between two bones is lit as brightly as the skin beside it", async () => {
      await Studio.scene({}); await until(() => sceneOpen() && window.S3View, "Scene");
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:60px;height:60px;opacity:0;pointer-events:none"}));
      const real = f3dTex;
      f3dTex = () => Promise.resolve({w: 1, h: 1, rgba: new Uint8Array([200, 200, 200, 255])});
      let view;
      try {
        // a square facing the camera, half on each of two bones
        const each = v => Array.from({length: 4}, () => v).flat();
        const mesh = {n: 4, pos: b64(new Float32Array([-1, 0, -1, 1, 0, -1, 1, 0, 1, -1, 0, 1])), nor: b64(new Float32Array(each([0, 1, 0]))), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2])),
          rig: {idx: b64(new Uint8Array(each([0, 1, 0, 0]))), w: b64(new Float32Array(each([0.5, 0.5, 0, 0]))), joints: b64(new Float32Array([0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]))}};
        view = S3View(cv, [{body: {mesh, tex: "a"}}], {size: [60, 60], backdrop: () => [[0, "#000"], [1, "#000"]], places: [], shadows: () => false, frame: {s: 0.8, cx: 0, cz: 0}});
        await new Promise((r, no) => { view.whole().then(r); setTimeout(() => no(new Error("the view never had its pictures")), 6000); });
        const lit = a => {   // (the two bones turned a degrees apart, about the line up the middle)
          const h = a * Math.PI / 360, bone = s => ({q: [0, 0, s * Math.sin(h / 2), Math.cos(h / 2)], t: [0, 0, 0]});
          view.poseActor(0, [bone(1), bone(-1)]); view.draw(0, 0, 1, 0, [0, 0]);
          const px = new Uint8Array(4); view.gl.readPixels(30, 30, 1, 1, view.gl.RGBA, view.gl.UNSIGNED_BYTE, px); return px[0]; };
        const flat = lit(0), bent = lit(120);
        ok(flat > 60, "the square is lit: " + flat);
        ok(Math.abs(bent - flat) <= 3, `as bright bent as flat: ${bent} against ${flat}`);
      } finally { f3dTex = real; view?.close?.(); cv.remove(); await closeScene(); }
    });

    await check("plan 252: a message about something that went wrong stays until it's closed, at the top of the side panel", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      try {
        const S = S8();
        S.err = "Couldn't play that move: it isn't in the game. Try again."; K8().sideAndTop();
        ok(/Couldn't play that move/.test(q("#studioScene").textContent), "said to begin with");
        const w = q("#scWeather"); w.selectedIndex = 1; w.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => S.scene.weather, "the weather changed"); await sleep(200);
        ok(/Couldn't play that move/.test(q("#studioScene .sc-right").firstElementChild.textContent), "still there after the next thing done, first in the panel (829)");
        q("#scErrX").click(); await sleep(50);
        ok(!S.err && !/Couldn't play that move/.test(q("#studioScene").textContent), "gone once closed");
        S.err = "Couldn't save that."; await closeScene();
        await Studio.scene({}); await until(() => sceneOpen(), "Scene again");
        ok(!/Couldn't save that/.test(q("#studioScene").textContent), "nor is it there the next time Scene opens");
      } finally { S8().err = ""; await closeScene(); }
    });

    await check("plan 255: a baby in Faces: why it's only a head is said, and nothing about missing clothes", async () => {
      const baby = {first: "Pip", age: "Baby", gender: "Female", guid: "0000bbbb"};
      eq(f3dMissingText(baby, {missing_cc: ["clothes"]}), "", "no word of clothes that are never drawn");
      ok(/missing from Downloads/.test(f3dMissingText({...baby, age: "Child"}, {missing_cc: ["clothes"]})), "a child's still named");
      ok(/baby's head only|Only a baby's head/.test(typeof BABY_HEAD === "string" ? BABY_HEAD : ""), "what's said instead");
    });

    await check("plan 256: a long list of Sims can be searched, and a short one is left alone", async () => {
      const box = document.body.appendChild(document.createElement("div"));
      const opts = n => `<option value="">Nobody</option><optgroup label="In your households">${Array.from({length: n}, (_, i) => `<option value="g${i}">Person${i} ${i % 2 ? "Goth" : "Caliente"} · Adult</option>`).join("")}</optgroup>`;
      box.innerHTML = `<select id="short8">${opts(5)}</select><label>Sim <select id="long8">${opts(60)}</select></label>`;
      try {
        simFinder(q("#short8")); simFinder(q("#long8"));
        eq(box.querySelectorAll("input[type=search]").length, 1, "one search box, above the long list");
        const f = box.querySelector("input"), sel = q("#long8"), told = [], shut = sel.offsetHeight, wide = sel.offsetWidth;
        sel.value = "g3"; sel.onchange = () => told.push(sel.value);
        const type = v => { f.value = v; f.dispatchEvent(new Event("input", {bubbles: true})); };
        type("goth person1");
        eq([...sel.options].map(o => o.value), ["g1", "g11", "g13", "g15", "g17", "g19"], "only the Sims with every word");
        ok(sel.size > 1, "shown as a list");
        ok(Math.abs(sel.offsetHeight + parseFloat(getComputedStyle(sel).marginBottom) - shut) < 2, "525: what's below stays where it is");
        eq(sel.offsetWidth, wide, "624: and what's beside it");
        key("ArrowDown", f); key("Enter", f);
        eq([told.join(), sel.value, sel.options.length, sel.size, f.value], ["g11", "g11", 61, 0, ""], "the arrows and Enter choose, and the whole list is back");
        sel.options[1].parentElement.label = "Goth household"; type("household"); eq([...sel.options].filter(o => !o.disabled).length, 0, "525: the word household isn't a name");
        type(""); sel.options[1].parentElement.label = "In your households"; type("househ"); eq([...sel.options].filter(o => !o.disabled).length, 0, "624: nor is a heading");
        type("nobody at all"); eq([...sel.options].filter(o => !o.disabled).length, 0, "no match");
        ok(/No Sim here matches/.test(sel.textContent), "said");
        let through = 0; const hear = e => { if (e.key === "Escape") through++; };
        document.addEventListener("keydown", hear);
        key("Escape", f); document.removeEventListener("keydown", hear);
        eq([sel.value, sel.options.length, through, told.length], ["g11", 61, 0, 1], "Esc puts the list back and closes nothing else");
        sel.innerHTML = opts(40); simFinder(sel);
        eq(box.querySelectorAll("input[type=search]").length, 1, "a list filled again keeps its one box");
        type("person7"); eq([...sel.options].map(o => o.value), ["g7"], "and it looks in the new list");
      } finally { box.remove(); }
    });

    await check("524: the guide over Scene starts at its search box, and its keys aren't Scene's", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      try {
        Studio.guide(Studio.help[0].id); const g = q("#studioGuide");
        eq([g.open, g.scrollTop, document.activeElement?.id], [true, 0, "sgQ"], "at the top, ready to search");
        const e = new KeyboardEvent("keydown", {key: "Escape", bubbles: true, cancelable: true}); q("#sgQ").dispatchEvent(e);
        ok(!e.defaultPrevented, "Esc is left to the guide"); ok(sceneOpen(), "and Scene stays open");
      } finally { q("#studioGuide")?.close(); await closeScene(); }
    });

    await check("plan 257: Scene's Add box lists Sims, pets or furniture on their own", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      try {
        q("#scAddTop").click();
        await until(() => q("#scAddList .sc-addgrp"), "the Add box");
        const shown = () => qa("#scAddList .sc-addgrp").filter(visible8).map(g => g.querySelector("h4").textContent);
        const all = shown();
        ok(all.some(t => /^Furniture/.test(t)) && all.some(t => !/^Furniture|^Pets/.test(t)), "both kinds to begin with: " + all);
        press8("#scDialog", /^Furniture$/);
        ok(shown().length && shown().every(t => /^Furniture/.test(t)), "only furniture: " + shown());
        press8("#scDialog", /^Sims$/);
        ok(shown().length && !shown().some(t => /^Furniture|^Pets/.test(t)), "only Sims: " + shown());
        const find = q("#scAddFind"); find.value = "bed"; find.oninput();
        press8("#scAddNone", /^Look in everything$/); ok(shown().some(t => /^Furniture/.test(t)), "528: found under another button: " + shown());
        find.value = ""; find.oninput();
        press8("#scDialog", /^Everything$/); eq(shown(), all, "and all of it again");
      } finally { S8().addKind = ""; q("#scDialog [data-sc-dlg-close]")?.click(); await closeScene(); }
    });

    await check("plan 259: a long caption is broken into lines and stays inside the picture", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const S = S8(), was = S.scene.captions, real = CanvasRenderingContext2D.prototype.fillText, drawn = [];
      try {
        CanvasRenderingContext2D.prototype.fillText = function (t, x, y, ...a) {
          const w = this.measureText(t).width, l = this.textAlign === "center" ? x - w / 2 : x;
          drawn.push([String(t), l, l + w, y]); return real.call(this, t, x, y, ...a); };
        const cv = document.createElement("canvas"); cv.width = 800; cv.height = 450;
        const src = document.createElement("canvas"); src.width = 800; src.height = 450;
        const lines = (kind, text, x, y) => { S.scene.captions = [{id: "c1", kind, who: "", x, y, text}]; drawn.length = 0; K8().compose(src, cv.getContext("2d"), 800, 450, {}); return drawn.filter(d => text.replace(/\s/g, "").includes(d[0].replace(/\s/g, ""))); };
        const long = "The day the Baldwins moved in it rained from breakfast until long after the last guest had gone home, and nobody minded in the least";
        const got = lines("caption", long, 0.5, 0.9);
        ok(got.length > 1, "more than one line"); eq(got.map(d => d[0]).join(" "), long, "every word still there");
        ok(got.every(d => d[1] >= 0 && d[2] <= 800 && d[3] > 0 && d[3] < 450), "inside the picture: " + JSON.stringify(got.map(d => d.slice(1).map(Math.round))));
        const word = lines("caption", "W".repeat(90), 0.5, 0.5);
        ok(word.length > 1 && word.every(d => d[1] >= 0 && d[2] <= 800), "one very long word is broken too");
        const edge = lines("speech", "Hello there from the edge", 0.02, 0.2);
        ok(edge.length && edge.every(d => d[1] >= 0), "a bubble at the edge is kept inside");
        eq(lines("caption", "Home", 0.5, 0.5).length, 1, "a short one is one line");
      } finally { CanvasRenderingContext2D.prototype.fillText = real; S.scene.captions = was; await closeScene(); }
    });

    await check("plan 262: every face slider has a name in words", async () => {
      const names = "browarchstraight browbackfwd broworbitshape browrolloutin browupdown browzscale cheeksthinfat chinbackfwd chinpointflat chintaperflare chinupdown chkbonesfwdback chkbonesupdown chkbonesweakstrong earsbigsmall eyelashbigsmall eyesbackfwd eyesbroadnarr eyesinout eyesmoonshape eyesorbitupdown eyesrolloutin eyessmallbig eyessquintwide eyesupdown facelnarrwide faceshortlong faceunarrwide foreheadinout jawbackfwd jawnarrwide jawsquareangle lipzscale mouthcornersdownup mouthcornersfwdback mouthinout mouthliprosebudl mouthliprosebudu mouthlipthickthinl mouthlipthickthinu mouthupdown mouthwidth nosearchscaley nosebackfwd nosebridgenarrwide noseconcaveconvex noselongshort nosenarrwide nosenostrilsnarrwide nosesmallbig nosetiprot nosetipturnupdown nosetipupdown noseupdown".split(" ");
      const said = names.map(n => StudioScene.sliderLabel("uumod" + n));
      eq(said.filter(t => /concave|convex|thickthin|fwd|zscale|rosebud|narr|squint/i.test(t) || !/^[A-Z][a-z]/.test(t)), [], "none is the game's own run-together name");
      eq(names.filter((n, i) => said.indexOf(said[i]) !== i), [], "no two are called the same");
      eq([StudioScene.sliderLabel("uumodnoseconcaveconvex"), StudioScene.sliderLabel("uumodchinpointflat")], ["Nose bridge curve", "Chin point"], "two of them");
    });

    await check("plan 263: the guide has a Faces part, and a search with no match shows its message", async () => {
      Studio.guide(); await until(() => qa(".help-sec").length > 3, "the guide");
      try {
        const heads = qa(".help-toc [data-help-jump], .help-toc button").map(b => b.textContent);
        ok(heads.includes("Faces"), "Faces among its parts: " + heads);
        const root = q(".help-sec").closest(".help, .sc-dlg, [role=dialog]") || q(".help-sec").parentElement, none = root.querySelector(".help-none"), f = root.querySelector("input[type=search]");
        let to = 0; none.scrollIntoView = () => { to++; };
        f.value = "zzzxq"; f.dispatchEvent(new Event("input", {bubbles: true}));
        await until(() => !none.hidden, "the message"); ok(to > 0, "brought into view");
      } finally { key("Escape", q("input[type=search]") || document.body); qa("button").find(b => visible8(b) && b.textContent === "Close")?.click(); await sleep(200); }
    });

    await check("plan 264: a photo that won't open, steps before a photo, and names for scenes", async () => {
      ok(/damaged/.test(Studio.badPicture({name: "me.jpg", type: "image/jpeg"})) && /JPEG or PNG/.test(Studio.badPicture({name: "me.pdf", type: "application/pdf"})), "a JPEG that won't open is damaged; a PDF is the wrong kind");
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      try {
        const S = S8(), was = [S.scene.sims, S.scene.name];
        S.scene.name = ""; S.scene.sims = ["Mortimer Goth", "Bella Goth", "Mortimer Goth", "Mortimer Goth"].map(name => ({name}));
        const two = K8().sceneTitle(); S.scene.sims = ["Ann", "Bo", "Cy", "Di", "Ed", "Flo"].map(name => ({name})); const six = K8().sceneTitle();
        [S.scene.sims, S.scene.name] = was;
        eq([two, six], ["Mortimer and Bella", "Ann, Bo, Cy and 3 others"], "each name once, and not a list of everyone");
        StudioScene.photoDialog(); await until(() => q("#scPhSteps"), "the photo window");
        eq(qa("#scPhSteps [data-ph-step]").map(b => b.disabled), [false, true, true, true, true], "only Photo can be pressed before there's a photo");
      } finally { q("#scDialog [data-sc-dlg-close]")?.click(); await closeScene(); }
    });

    await check("935: the photo window says what an elder's made hair colour does", async () => {
      const made = await api("/api/studio/photosim", {sim: {name: "Rosa", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", style: "1c050000:0000abcd", sname: "plum"}});
      const real = window.api; let grey = true;
      window.api = async (p, b) => p.startsWith("/api/studio/photosim/ingame?") ? {sims: [], hair: "hair", hair_ages: ["Teen", "Adult", "Elder"], ...(grey ? {hair_grey: true} : {})} : real(p, b);
      const says = async () => {
        StudioScene.photoDialog({...(await real("/api/studio/photosims")).sims.find(v => v.id === made.id), v: 2});
        await until(() => q("#scPhGameAge") && /hair colour goes in/.test(q(".sc-phgame").textContent), "the In the game part", 200000);   // (it waits for the game's 3D files to be read, over a minute on a busy PC; the tracker allows 300 s. As below: its first opening of all is the slow one)
        q("#scPhGameAge").value = "Elder"; q("#scPhGameAge").dispatchEvent(new Event("change", {bubbles: true}));
        return q(".sc-phgame").textContent;
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        const now = await says(); q("#scDialog [data-sc-dlg-close]").click(); await until(() => q("#scDialog").hidden, "closed");
        grey = false; const before = await says();
        eq([/As an elder their hair is grey\. Made younger in Create-a-Sim, they wear your colour\./.test(now), /hairstyle that yours was made from, in grey/.test(before)], [true, true], now.slice(0, 900));
      } finally {
        window.api = real; q("#scDialog [data-sc-dlg-close]")?.click(); await closeScene();
        await api("/api/studio/photosim/delete", {id: made.id});
      }
    });

    await check("1491, 1451: a photo Sim's kept photos stay with them, and a bottom that was found is still one when they're opened again", async () => {
      const pic = async colour => {
        const c = Object.assign(document.createElement("canvas"), {width: 64, height: 64}), g = c.getContext("2d"); g.fillStyle = colour; g.fillRect(0, 0, 64, 64);
        return (await api("/api/studio/picture", {data: c.toDataURL("image/jpeg").split(",")[1]})).id;
      };
      const [first, side] = [await pic("#a63"), await pic("#36a")], low = "1c050000:0000abce";
      const made = await api("/api/studio/photosim", {sim: {name: "Orla", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black", outfit: "1c050000:0000abcd", oname: "A top", bottom: low, bname: "A skirt", photo: first, photos: [{photo: side, kind: "side", yaw: 1.2}]}});
      const kept = async () => { const s = (await api("/api/studio/photosims")).sims.find(v => v.id === made.id); return [s.photo || "", (s.photos || []).map(x => x.photo)]; };
      const open = async () => {
        StudioScene.photoDialog((await api("/api/studio/photosims")).sims.find(v => v.id === made.id));
        await until(() => q("#scPhBody") && !q("#scPhSave").closest("[inert]"), "the window", 20000);
      };
      const save = async () => { const n = qa("#toast").length; q("#scPhSave").click(); await until(() => !StudioScene.photoOpen.saving && StudioScene.photoOpen.saved, "saved"); await sleep(50); };
      const shut = async () => { q("#scDialog [data-sc-dlg-close]")?.click(); await sleep(20); q("#scPhLeave button:last-of-type")?.click(); };
      const store0 = store.get("phLow", {});
      try {
        eq(await kept(), [first, [side]], "as saved");
        store.set("phLow", {[made.id]: low});
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        await open(); ok(/the closest to the photo/.test(q("#scPhWornWith").textContent), "the bottom they were given reads as chosen: " + q("#scPhWornWith").textContent);
        await until(() => StudioScene.photoOpen.src, "their photo back");
        // (a photo added makes the face again: a spec with no photo in it)
        StudioScene.photoOpen.spec = {...StudioScene.photoOpen.spec, photo: ""}; await save();
        eq(await kept(), [first, [side]], "both photos kept"); await shut();
        // (1651) their photo can't be read when the window opens: saved then, it's still theirs, and the file's still kept
        const realFetch = window.fetch; let tried = 0;
        window.fetch = async (u, ...a) => String(u).includes("/api/studio/picture?id=" + first) ? (tried++, new Response("{}", {status: 503})) : realFetch(u, ...a);
        try {
          await open(); await until(() => !q("#scPhAgain").hidden && /still kept with them/.test(q("#scPhAgain").textContent), "said");
          ok(q("#scPhKeep").checked, "Keep the photos stays ticked"); StudioScene.photoOpen.spec = {...StudioScene.photoOpen.spec, photo: ""}; await save();
        } finally { window.fetch = realFetch; }
        eq([await kept(), (await fetch("/api/studio/picture?id=" + first)).status], [[first, [side]], 200], "still theirs"); await shut();
        // one whose first photo was let go of by 8.90 or 8.91: a save doesn't lose the others too
        await api("/api/studio/photosim", {id: made.id, sim: {...(await api("/api/studio/photosims")).sims.find(v => v.id === made.id), photo: ""}});
        await open(); ok(!q("#scPhAgain").hidden && /brings back the one from another angle/.test(q("#scPhAgain").textContent), "says what's kept: " + q("#scPhAgain").textContent);
        await save(); eq(await kept(), ["", [side]], "the other angle still kept");
        // (1701) saved again in the same window: nothing's sent again, twice as much each time
        const realApi = window.api, sent = []; window.api = async (p, b) => { if (p === "/api/studio/picture" && b) sent.push(p); return realApi(p, b); };
        try { await save(); await save(); } finally { window.api = realApi; }
        eq([sent.length, StudioScene.photoOpen.unread.length, await kept()], [0, 1, ["", [side]]], "saved twice more");
      } finally { store.set("phLow", store0); await shut(); await closeScene(); await api("/api/studio/photosim/delete", {id: made.id}); }
    });

    await check("plan 264: Save and close keeps a photo Sim's changes and closes", async () => {
      const made = await api("/api/studio/photosim", {sim: {name: "Rana", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black"}});
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        StudioScene.photoDialog({...(await api("/api/studio/photosims")).sims.find(v => v.id === made.id), v: 2});
        await until(() => q("#scPhBody") && q("#scPhSave") && q(".sc-phgame"), "the window, its In the game part read (its clicks wait for that first)", 200000);   // (the face sliders are worked out from nothing here: 4 s, or 11 on a busy PC; players do it once)
        // (1037) what the last try said goes when the age is changed
        const real = window.api; window.api = async (p, b) => p === "/api/studio/photosim/ingame" && b ? {error: "The game is open."} : real(p, b);
        try {
          for (const id of ["#scPhGameGo", "#scPhGameYes"]) (await until(() => q(id) && !q(id).disabled && q(id), id)).click();
          await until(() => /is open/.test(q("#scPhGameMsg")?.textContent) && q("#scPhGameAge"), "why they can't go in");
        } finally { window.api = real; }
        q("#scPhGameAge").value = "Teen"; q("#scPhGameAge").dispatchEvent(new Event("change", {bubbles: true}));
        eq([q("#scPhGameMsg").textContent, q("#scPhGameAge").value], ["", "Teen"], "nothing left from the age before");
        // (1060) what isn't about that age stays: that they're saved, without what was left off for it, and a new eye colour still to save
        const got = window.api; window.api = async (p, b) => p === "/api/studio/photosim/ingame" && b ? {ok: true, held: 1} : got(p, b);
        const older = v => { q("#scPhGameAge").value = v; q("#scPhGameAge").dispatchEvent(new Event("change", {bubbles: true})); return q("#scPhGameMsg").textContent; };
        try {
          for (const id of ["#scPhGameGo", "#scPhGameYes"]) (await until(() => q(id) && !q(id).disabled && q(id), id)).click();
          await until(() => /^Saved\. Next, .* 1 face value was brought/.test(q("#scPhGameMsg")?.textContent) && q("#scPhGameAge"), "saved, with a note");
        } finally { window.api = got; }
        eq([/^Saved\. Next, start the game .* in the Sim Bin\.$/.test(older("Adult")), /^Saved\. Next/.test(older("Teen"))], [true, true], "still saved: " + q("#scPhGameMsg").textContent);
        const body = q("#scPhBody"); body.value = "fit"; body.dispatchEvent(new Event("change", {bubbles: true}));
        q("#scDialog [data-sc-dlg-close]").click();
        await until(() => q("#scPhLeave"), "the question");
        press8("#scPhLeave", /^Save and close$/);
        await until(() => q("#scDialog").hidden, "saved and closed");
        eq((await api("/api/studio/photosims")).sims.find(v => v.id === made.id).body, "fit", "the change was kept");
      } finally {
        if (!q("#scDialog")?.hidden) { q("#scDialog [data-sc-dlg-close]")?.click(); q("#scPhLeaveGo")?.click(); }
        await closeScene(); await api("/api/studio/photosim/delete", {id: made.id});
      }
    });

    await check("1003, 1005, 1021: what's said of a photo Sim's glasses and jewellery goes by the age they go in at", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const kt = StudioScene.kit, T = await kt.accTable(), say = (acc, sex, age) => kt.accGameSay({acc, sex}, age);
      const has = (menu, at, not = "") => Object.keys(T[menu]).find(k => T[menu][k].at[at] && !T[menu][k].at[not]), day = Object.keys(T.glasses).find(k => T.glasses[k].day?.includes("3f") && T.glasses[k].at["3m"]);
      eq(say({nose: has("nose", "3f", "1f")}, "f", "Child"), ["Their nose piece isn't made for a child, so it's left off."], "a nose piece on a child: nothing about everyday clothes");
      eq(say({nose: has("nose", "3f", "1f"), earrings: has("earrings", "3f")}, "f", "Adult"), ["In the game their earrings and nose piece show with everyday clothes only."], "both on an adult");
      eq(kt.accGameSay({acc: {earrings: has("earrings", "3f")}, sex: "f"}, "Adult", "formal wear"), ["In the game their earrings show with everyday clothes and their formal wear only."], "1096: and with a formal outfit chosen for them");
      const ph = {spec: {outfit: "a:1", sex: "f"}, body: {keys: ["a:1", ""], cats: 16, kept_for: "a:1", kept_off: {Teen: "age", Elder: "bottom", Child: "off"}}};
      eq(kt.wornForSay(ph, "Adult"), "In the game they wear these as pyjamas, and the game's choice every day.", "1126");
      eq(["Teen", "Elder", "Child"].map(a => kt.wornForSay(ph, a)), ["The clothes you chose aren't made for a teen, so in the game they wear the game's choice.",
        "Nothing goes with that top as pyjamas: the game's own bottoms are all for every day. In the game they wear the game's choice, unless you choose a full outfit or a bottom from Downloads.",
        "The tracker isn't putting clothes for that in the game for now, so they wear the game's choice."], "1123, 1124: said before they go in, not promised");
      eq([kt.wornForSay({...ph, body: {...ph.body, kept_for: "a:2", cats: 7}}, "Teen"), kt.wornForSay({...ph, body: {...ph.body, cats: 7}}, "Adult")], ["", ""], "nothing said of clothes that go in as they are");
      eq([say({glasses: day}, "f", "Adult"), say({glasses: day}, "m", "Adult"), say({}, "f", "Adult")], [["In the game their glasses show with everyday clothes only."], [], []], "the designer sunglasses, a woman's only");
      eq(say({glasses: has("glasses", "3f", "4f") || "gone"}, "f", "Elder").length, has("glasses", "3f", "4f") ? 1 : 0, "glasses not made for an elder");
      eq(say({necklace: "necklacechoker_pearl"}, "m", "Adult"), ["Their necklace isn't made for an adult, so it's left off."], "P7: a choker on a man");
      eq([["acc_nose"], ["blush", "acc_glasses", "acc_nose"], ["acc_necklace"], ["style"], undefined].map(kt.accOffSay), ["Their nose piece was left off.", "Their glasses and nose piece were left off.", "Their necklace was left off.", "", ""], "each by its own name afterwards");
      await closeScene();
    });

    await check("plan 260, 261, 264: Videos from Scene; the empty video is used again; an empty title adds nothing", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const b = q("#scVideos") || q('[data-sc-do="scVideos"]');
      ok(b, "Videos… in Scene's File menu"); b.click();
      await until(() => window.StudioVideos?.isOpen && StudioVideos.state.project, "the video editor over Scene");
      const V = StudioVideos.state, first = V.id, n = (await StudioVideos.list()).length;
      await StudioVideos.close(); await until(() => !StudioVideos.isOpen, "closed"); store.set("veLast", "");
      await StudioVideos.open({}); await until(() => StudioVideos.isOpen && V.project, "open again");
      eq([V.id, (await StudioVideos.list()).length], [first, n], "the same empty video, not another beside it");
      StudioVideos.kit.addDialog("title");
      await until(() => q("#veTitleIn"), "A title");
      press8("#veDialog", /^A title card/); await sleep(150);
      eq(V.project.clips.length, 0, "nothing added without words"); ok(visible8(q("#veTitleNone")) && document.activeElement === q("#veTitleIn"), "said, and the box is ready to type in");
      q("#veTitleIn").value = "Home"; press8("#veDialog", /^A title card/);
      await until(() => V.project.clips.length === 1, "a title card with words");
      StudioVideos.kit.seek(0); await sleep(200);
      const cv = qa("#studioVideos canvas").sort((a, c) => c.width * c.height - a.width * a.height)[0], px = cv.getContext("2d").getImageData(0, 0, cv.width, cv.height).data;
      let lit = 0; for (let i = 0; i < px.length; i += 4) if (px[i] > 120) lit++;
      ok(lit > 20, "the picture at 0:00 shows the first clip, not black");
    });

    await check("plan 261: a sound file of your own added in the video editor", async () => {
      StudioVideos.kit.addDialog("sound");
      await until(() => q('#veDialog [data-ve-snd="own"]'), "Music and sound");
      q('#veDialog [data-ve-snd="own"]').click();
      const inp = await until(() => q("#veOwnIn"), "Add a sound file…");
      file8(inp, "tune.wav", "audio/wav", wav8(0.5));
      await until(() => qa('#veDialog [data-ve-use^="own:"]').some(x => /tune/.test(x.dataset.name || x.closest("div")?.textContent || "")), "it's in the list, ready to use: " + q("#veDialog").textContent + qa("#toast .toast").map(t => t.textContent));
    });

    await check("plan 137: a stopped video says what's kept, and offers to carry on", async () => {
      key("Escape", q("#veDialog")); await until(() => q("#veDialog").hidden, "the Add box closed");
      const real = window.StudioVideoMake; let kept = 0.4, ran = 0;
      window.StudioVideoMake = {...(real || {}), make: ({job}) => new Promise(r => { ran++; job.kept = kept; const t = setInterval(() => { if (job.off) { clearInterval(t); r(null); } }, 20); })};
      try {
        q("#veMake").click(); await until(() => q("#veMkGo"), "the box"); q("#veMkGo").click();
        await until(() => q("#veMkStop"), "Stop");
        ok(StudioLeaving.unsaved().some(t => /video/i.test(t)), "plan 131: closing the window meanwhile names it");
        q("#veDialog [data-ve-x]").click(); await until(() => /still being made\. Press Stop first/.test(q("#toast").textContent), "522: × says why it stays");
        q("#veMkStop").click();
        await until(() => q("#veMkGo"), "stopped");
        ok(/kept \(40%\)/.test(q("#veDialog").textContent) && !/Nothing was made/.test(q("#veDialog").textContent), "the part made is kept: " + q("#veMkBody").textContent);
        eq(q("#veMkGo").textContent, "Carry on", "and the button carries on");
        kept = 0; q("#veMkGo").click(); await until(() => ran === 2 && q("#veMkStop"), "again"); q("#veMkStop").click(); await until(() => q("#veMkGo"), "stopped again");
        eq(q("#veMkGo").textContent, "Make the video", "nothing made yet: no part to carry on from");
        ok(!StudioLeaving.unsaved().some(t => /video/i.test(t)), "nothing to lose once it's stopped");
      } finally { window.StudioVideoMake = real; q("#veDialog [data-ve-cancel]")?.click(); }
    });

    await check("plan 138, 131: copying a video in can be stopped, and only what fits is counted", async () => {
      const real = window.StudioVideoMake, V = StudioVideos.state; let sent = 0, secs = 5, stoppable = true;
      window.StudioVideoMake = {...(real || {}), fileInfo: async () => ({ok: true, secs, sound: false}),
        uploadFile: (id, f, say, job = {off: false}) => new Promise((r, no) => { sent++; if (!stoppable) return r("0123456789abcdef.mp4"); const t = setInterval(() => { say?.(0.5); if (job.off) { clearInterval(t); no(new Error("it was stopped")); } }, 20); setTimeout(() => { clearInterval(t); no(new Error("never stopped")); }, 6000); })};
      try {
        StudioVideos.kit.addDialog("files"); const inp = await until(() => q("#veFileIn"), "Video files");
        const clips = V.project.clips.length;
        file8(inp, "beach.mp4", "video/mp4", new Uint8Array(64));
        const stop = await until(() => qa("#veDialog button").find(b => visible8(b) && b.textContent === "Stop"), "a Stop button");
        ok(StudioLeaving.unsaved().some(t => /video/i.test(t)), "closing the window meanwhile names it");
        stop.click(); await until(() => /Stopped\. beach wasn't added\./.test(q("#veDialog").textContent), "stopped");
        eq(V.project.clips.length, clips, "nothing added");
        // a video already 10 minutes long: refused before anything is copied, a slowed clip counted at the length it plays
        const was = V.project.clips; sent = 0; stoppable = false;
        V.project.clips = [{...was[0], id: "c0000009", kind: "vid", m: "0123456789abcdef.mp4", len: 320, in: 0, out: 310, speed: 0.5}];
        file8(q("#veFileIn"), "beach.mp4", "video/mp4", new Uint8Array(64));
        await until(() => /already 10 minutes long/.test(q("#veDialog").textContent), "refused"); eq(sent, 0, "without copying it first");
        V.project.clips = was;
      } finally {
        window.StudioVideoMake = real; if (!q("#veDialog").hidden) key("Escape", q("#veDialog"));
      }
    });

    await check("plan 130: what deleted videos take, with a way to clear them where they're deleted", async () => {
      const realApi = window.api, asked = []; let gone = 5e6;
      window.api = (u, b, ...a) => { if (/edit\/list/.test(u)) return Promise.resolve({videos: [{id: "0123456789abcdef", name: "One", clips: 1, secs: 3, updated: 1}], removed: gone}); if (/studio\/clear/.test(u)) { asked.push(b.what); gone = 0; return Promise.resolve({ok: true}); } return realApi(u, b, ...a); };
      const realAsk = window.ask; window.ask = Object.assign(async o => { asked.push(o.title); return true; }, {leaveYes: true});
      try {
        press8("#studioVideos", /^Open a video/);
        const b = await until(() => qa("#veDialog button").find(x => /^Clear them/.test(x.textContent)), "Clear them…");
        ok(/still kept: (4\.8|5)/.test(q("#veDialog").textContent), "how much: " + q("#veDialog").textContent);
        let told = 0; addEventListener("studio-removed-cleared", () => told++, {once: true});
        b.click(); await until(() => asked.length === 2, "cleared"); await until(() => told, "521: messages with Undo are told");
        eq(asked, ["Clear deleted videos?", "removedvideos"], "asked first, then only the deleted videos");
        await until(() => !/still kept/.test(q("#veDialog").textContent), "and the line goes");
      } finally { window.api = realApi; window.ask = realAsk; if (!q("#veDialog").hidden) key("Escape", q("#veDialog")); await StudioVideos.close(); await sleep(200); await closeScene(); }
    });

    await check("plan 132: casting a music video, the song stays where the dancer was clicked", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const host = document.body.appendChild(document.createElement("div")); let st, was;
      try {
        if (!window.StudioMusicVideo) await StudioScene.musicVideo();
        await until(() => window.StudioMusicVideo, "the music video maker");
        st = StudioMusicVideo.state; was = [st.box, st.url, st.p];
        host.innerHTML = `<div id="mvBody"></div>`; qa("#mvBody").forEach(e => { if (!host.contains(e)) e.id = "mvBodyWas"; });
        st.box = host; st.url = URL.createObjectURL(new Blob([wav8(6)], {type: "audio/wav"}));
        st.p = {name: "Song", cast: [], shots: [[0, 6]], parts: []};
        StudioMusicVideo.castStep();
        await until(() => q("#mvVid")?.duration > 5, "the song"); q("#mvVid").currentTime = 4;
        await until(() => Math.abs(q("#mvVid").currentTime - 4) < 0.1, "paused at 4 seconds");
        const old = q("#mvVid"); StudioMusicVideo.castStep();   // (as after each dancer)
        ok(q("#mvVid") !== old, "drawn again");
        await until(() => Math.abs(q("#mvVid").currentTime - 4) < 0.1, "still at 4 seconds", 3000);
      } finally { host.remove(); qa("#mvBodyWas").forEach(e => { e.id = "mvBody"; }); if (st) [st.box, st.url, st.p] = was; q("#scDialog [data-sc-dlg-close]")?.click(); await closeScene(); }
    });

    await check("plan 818: copy a movement, preview it, Discard: the scene, its steps of Undo and the choices are as they were", async () => {
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && S8().scene.sims.length === 1, "Arthur in the scene");
      const bones = [["pelvis", -1, [0, 0, 1]], ["l_thigh", 0, [-0.08, 0, -0.05]], ["l_calf", 1, [0, 0, -0.45]], ["l_foot", 2, [0, 0, -0.43]], ["l_toe", 3, [0, 0.12, -0.054]],
                     ["r_thigh", 0, [0.08, 0, -0.05]], ["r_calf", 5, [0, 0, -0.45]], ["r_foot", 6, [0, 0, -0.43]], ["r_toe", 7, [0, 0.12, -0.054]],
                     ["spine1", 0, [0, 0, 0.15]], ["spine2", 9, [0, 0, 0.15]], ["head", 10, [0, 0, 0.3]],
                     ["l_upperarm", 10, [-0.18, 0, 0.1]], ["l_forearm", 12, [0, 0, -0.28]], ["l_hand", 13, [0, 0, -0.26]],
                     ["r_upperarm", 10, [0.18, 0, 0.1]], ["r_forearm", 15, [0, 0, -0.28]], ["r_hand", 16, [0, 0, -0.26]]];
      const sk = {names: bones.map(b => b[0]), at: Object.fromEntries(bones.map((b, i) => [b[0], i])), parent: bones.map(b => b[1]), t: bones.map(b => b[2]), q: bones.map(() => [0, 0, 0, 1])};
      Object.assign(S8().actors[0], {sk, start0: sk});   // (no game here: a body of plain bones)
      const real = window.api, able = S3View.able, asked = [], was = store.get("scMvCam", false);
      S3View.able = () => false;   // (nor anything to draw: the choices and the movement are what's tried)
      window.api = (p, b) => p === "/api/studio/video/drop" ? (asked.push(b), Promise.resolve({gone: true})) : real(p, b);
      try {
        const cv = document.createElement("canvas"); cv.width = 320; cv.height = 240; document.body.appendChild(cv);
        const g = cv.getContext("2d"), stream = cv.captureStream(15), rec = new MediaRecorder(stream, {mimeType: "video/webm"}), parts = [];
        rec.ondataavailable = e => { if (e.data.size) parts.push(e.data); };
        const ended = new Promise(r => { rec.onstop = r; });
        rec.start(); for (let k = 0; k < 40; k++) { g.fillStyle = k % 2 ? "#345" : "#346"; g.fillRect(0, 0, 320, 240); await sleep(66); }
        rec.stop(); await ended; stream.getTracks().forEach(t => t.stop()); cv.remove();
        const J = [[0, -0.62, -0.08], [0.03, -0.66, -0.07], [0.03, -0.66, -0.07], [0.04, -0.66, -0.06], [-0.03, -0.66, -0.07], [-0.03, -0.66, -0.07], [-0.04, -0.66, -0.06], [0.07, -0.64, 0], [-0.07, -0.64, 0],
                 [0.02, -0.57, -0.07], [-0.02, -0.57, -0.07], [0.18, -0.45, 0], [-0.18, -0.45, 0], [0.22, -0.18, 0], [-0.22, -0.18, 0], [0.24, 0.08, -0.02], [-0.24, 0.08, -0.02],
                 [0.25, 0.13, -0.03], [-0.25, 0.13, -0.03], [0.24, 0.14, -0.04], [-0.24, 0.14, -0.04], [0.23, 0.12, -0.04], [-0.23, 0.12, -0.04], [0.1, 0, 0], [-0.1, 0, 0],
                 [0.1, 0.42, -0.01], [-0.1, 0.42, -0.01], [0.1, 0.82, 0.02], [-0.1, 0.82, 0.02], [0.1, 0.86, 0.06], [-0.1, 0.86, 0.06], [0.11, 0.88, -0.1], [-0.11, 0.88, -0.1]], n = 15;
        const at = f => { const s = 0.1 * Math.sin(f / 3), P = J.map(([x, y, z], i) => [x + (i > 12 && i < 23 ? s : 0), y, z, 1]); return {w: P, img: P.map(q => [0.5 + q[0] * 0.3, 0.5 + q[1] * 0.3])}; };
        const list = Array.from({length: n}, (_, f) => at(f)), frames = Object.assign(list.map(p => [p]), {cuts: new Set([7]), vw: 320, vh: 240}), two = list.map(p => ({...p, img: p.img.map(q => [q[0] + 0.2, q[1]])}));
        const tracks = [list, two].map(f => ({f, seen: 1, clear: 1, aspect: 4 / 3, cuts: new Set([7]), stillCamera: true}));
        const looked = new Map(tracks.map(t => [t, {track: {...t, f: t.f.slice()}, hands: [], face: []}]));
        const before = JSON.stringify(S8().scene), steps = S8().done.length;
        const asLeft = (gave = new Map([[0, 0], [1, -1]]), over = {}) => StudioScene.motionDialog(0, {url: URL.createObjectURL(new Blob(parts, {type: "video/webm"})), name: "A made-up dance", trim: {from: 0, to: 1}, cuts: [7 / 15], speed: 1, from: 0, step: 1 / 15, n, frames, tracks, looked,
          srcFile: null, srcId: "0123456789abcdef", foundAs: "", findPace: 0.4, pins: [], fix: null, smoothWas: null, gave, ...over});
        asLeft();
        await until(() => q("#scMvMake") && q("#scMvMake").offsetParent && !q("#scMvMake").disabled && q("#scMvBody").dataset.step === "2", "the people found, as they were left", 15000);
        ok(/The picture cuts once here/.test(q("#scMvWho").textContent) && q("#scMvNextCut"), "two people and a cut: said, with a way to see it (812)");
        q("#scMvMake").click();
        await until(() => q("#scMvBody").dataset.step === "3" && !q("#scMvUse").disabled, "the preview", 20000);
        // (28 Dec) told that they sit, the movement is made again; the choice is this person's own
        const sits = q("#scMvChoose [data-sits]"), said1 = q("#scCpSay").innerHTML;
        eq([[...sits.options].map(o => o.textContent), sits.value, q("#scMvChoose").querySelectorAll("[data-sits]").length], [["Work it out", "Sitting all through", "Standing all through"], "", 1], "sitting or standing, for the one person copied");
        sits.value = "sit"; sits.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => !q("#scMvUse").disabled && q("#scCpSay").innerHTML !== said1, "made again, sitting", 20000);
        const cam = [...q("#scMvChoose").querySelectorAll("input[type=checkbox]")].find(x => /amera/.test(x.closest("label").textContent));
        if (cam && !cam.checked) { cam.click(); await sleep(200); }
        q("#scMvDiscard").click(); await sleep(100);
        eq([q("#scDialog").hidden, JSON.stringify(S8().scene) === before, S8().done.length - steps], [true, true, 0], "the scene and Undo as they were");
        eq(store.get("scMvCam", false), was, "a choice made before Discard isn't kept (811)");
        eq(asked, [{id: "0123456789abcdef"}], "the tracker is told to let its copy of the video go (810)");
        for (const [helper, says] of [[false, "Copied in this window."], [true, "Copied with the capture helper."]]) {   // (28 Dec 2026) the Moves tab says how a movement was made, and Undo takes both away
          tracks.forEach(t => { t.helper = helper; }); asLeft();
          await until(() => q("#scMvMake") && q("#scMvMake").offsetParent && !q("#scMvMake").disabled && q("#scMvBody").dataset.step === "2", "the people again", 15000);
          q("#scMvMake").click(); await until(() => q("#scMvBody").dataset.step === "3" && !q("#scMvUse").disabled, "the preview again", 20000);
          eq(/can't copy the camera's moves/.test(q("#scMvChoose").textContent), helper, "why there's no camera to copy, for the helper only");
          q("#scMvUse").click(); await until(() => q("#scDialog").hidden && S8().scene.sims[0].motion, "used", 15000);
          eq(S8().scene.sims[0].motion.src, helper ? "helper" : "window", "how it was made, kept with it");
          eq([["front", ["dim"]], ["front", ["blurred", "smiling or talking"]], ["front", ["blurred"]], ["front", []], ["angled", ["dim"]], ["side", ["smiling or talking"]]].map(([kind, why]) => K8().leftOut({kind, L: [1], q: {why}})),
             [true, true, false, false, false, false], "(640, 658) which other photos are left out of the face");
          const r0 = S8().scene.sims[0], say = x => { const d = document.createElement("div"); d.innerHTML = K8().madeBy(x); return d.textContent; };   // (the made-up Sim has no 3D body, so no Moves tab)
          eq(say(r0), says, "and said under its name");
          eq(say({...r0, more: [{...r0.motion, src: helper ? "window" : "helper"}]}), helper ? "Movement 1: copied with the capture helper. Movement 2: copied in this window." : "Movement 1: copied in this window. Movement 2: copied with the capture helper.", "two made differently, each said");
          eq([say({motion: {...r0.motion, src: "constructor"}}), say({motion: {...r0.motion, src: ""}})], ["", ""], "nothing for one that doesn't say");
          while (S8().scene.sims[0].motion) { q("#scUndo").click(); await sleep(60); }
        }
        {   // (2308, 2311) someone picked who's gone for a whole shot is asked about once, and only moments in the part are asked for
          const n3 = 38, F3 = there => Array.from({length: n3}, (_, f) => there(f) ? at(f) : null), T3 = [F3(f => f < 28), F3(f => f < 10 || f === 17 || f > 24)].map((f, k) => ({...tracks[k], helper: false, pick: k, seen: 1, cuts: new Set([10, 25]), f}));
          for (const [doubts, first] of [[[], 17.5], [[{k: 10, who: 1, lost: false}], 13]]) {
            asLeft(undefined, {n: n3, tracks: T3, looked: new Map(), trim: {from: 0, to: 2.5}, cuts: [10 / 15, 25 / 15], frames: Object.assign(Array.from({length: n3}, (_, f) => T3.map(t => t.f[f]).filter(Boolean)), {cuts: new Set([10, 25]), doubts, vw: 320, vh: 240})});
            await until(() => q("#scMvUnsure") && q("#scMvUnsure").offsetParent, "moments to check", 15000);
            ok(/^Not sure of 2 moments/.test(q("#scMvUnsure").previousElementSibling.textContent), "one for each person: " + q("#scMvUnsure").previousElementSibling.textContent);
            q("#scMvUnsure").click(); await until(() => !q("#scMvPickBar").hidden, "the moments, one by one");
            ok(/^Moment 1 of 2 it wasn't sure of Person 2/.test(q("#scMvPickBar").textContent) && Math.abs(q("#scMvVid").currentTime * 15 - first) < 1, `in the shot they're missing from: ${q("#scMvPickBar").textContent.slice(0, 60)} at ${q("#scMvVid").currentTime}`);
            const part = (id, t) => { const el = q(id); el.value = t; for (const k of ["input", "change"]) el.dispatchEvent(new Event(k, {bubbles: true})); }, says = () => q("#scMvPickBar").textContent.slice(0, 48);
            part("#scTrimB", 1.5); ok(/^Moment 1 of 1 /.test(says()), "the part made shorter: only the moment in it: " + says());
            part("#scTrimB", 2.5); ok(/^Moment 1 of 2 it wasn't sure of Person 2/.test(says()), "made longer again: both: " + says());
            q("[data-pick-go='1']").click(); ok(/^Moment 2 of 2 it wasn't sure of Person 1/.test(says()), "the other: " + says());
            part("#scTrimA", 1.4); ok(/^Moment 1 of 1 it wasn't sure of Person 1/.test(says()), "the same one, first now: " + says());
            part("#scTrimB", 1.6); ok(q("#scMvPickBar").hidden, "none in it: the picking ends");
            q("#scDialog [data-sc-dlg-close]").click(); await sleep(50); StudioScene.copying.bgDone = null;   // (closed, it's kept for next time)
          }
          // (2315, 2316, 2318) each: whose frames there are, who was clicked, the click that found no one, the cuts; what's said, then where Check them or See the next one stops
          const F4 = (T, more) => Object.assign(Array.from({length: n3}, (_, f) => T.map(t => t.f[f]).filter(Boolean)), {cuts: new Set(), doubts: [], vw: 320, vh: 240, ...more});
          const asks = async (T, more, over, said) => {
            asLeft(undefined, {n: n3, tracks: T, looked: new Map(), trim: {from: 0, to: 2.5}, cuts: [], frames: F4(T, more), ...over});
            await until(() => q("#scMvMake") && q("#scMvMake").offsetParent && !q("#scMvMake").disabled && q("#scMvBody").dataset.step === "2", said, 15000);
          };
          const shut = async () => { q("#scDialog [data-sc-dlg-close]").click(); await sleep(50); StudioScene.copying.bgDone = null; };
          const lone = there => [{...tracks[0], helper: false, pick: undefined, seen: 1, cuts: new Set(), f: F3(there)}];
          await asks(lone(() => true), {missed: [{k: 20, who: 0}]}, {pins: [{who: 0, t: 20 / 15, x: 0.9, y: 0.5}]}, "a click that found no one");
          eq(q("#scMvUnsure")?.previousElementSibling.textContent, "No one was found where you clicked.", "a click that found no one is said");
          q("#scMvUnsure").click(); await until(() => !q("#scMvPickBar").hidden, "the click again"); ok(Math.abs(q("#scMvVid").currentTime * 15 - 20) < 1, "and shown again");
          const clicks = async () => { q("#scMvPick").click(); await until(() => !q("#scMvPickBar").hidden, "picking"); return +/\((\d+) picked\)/.exec(q("#scPickDone").textContent)[1]; };   // (2321)
          eq(/\((\d+) picked\)/.exec(q("#scPickDone").textContent)[1], "1", "the click is there to look at"); q("#scPickDone").click(); eq(await clicks(), 0, "Done without clicking them again: they aren't there, so it isn't asked again"); await shut();
          const two = [{who: 0, t: 12 / 15, x: 0.9, y: 0.5}, {who: 0, t: 20 / 15, x: 0.9, y: 0.5}], both = {missed: [{k: 12, who: 0}, {k: 20, who: 0}]};
          await asks(lone(() => true), both, {pins: two}, "two clicks that found no one"); q("#scMvUnsure").click(); await until(() => !q("#scMvPickBar").hidden, "the first");
          q("[data-pick-go='1']").click(); ok(/Done \(1 picked\)/.test(q("#scPickDone").textContent), "Next takes the first away"); q("[data-pick-go='-1']").click(); ok(/Done \(1 picked\)/.test(q("#scPickDone").textContent), "Previous takes none"); await shut();
          await asks(lone(() => true), both, {pins: two.slice()}, "two such clicks, then a shorter part"); q("#scMvUnsure").click(); await until(() => !q("#scMvPickBar").hidden, "the first of them");
          const A5 = q("#scTrimA"); A5.value = 1; for (const k of ["input", "change"]) A5.dispatchEvent(new Event(k, {bubbles: true}));
          q("#scPickDone").click(); eq(+(await clicks()), 2, "(2311) Done takes away no click they weren't taken to"); await shut();
          await asks([...lone(f => f > 25).map(t => ({...t, pick: 0})), ...lone(() => true)], {}, {pins: [{who: 0, t: 28 / 15, x: 0.5, y: 0.5}]}, "someone found late");
          q("#scMvUnsure").click(); await until(() => !q("#scMvPickBar").hidden, "where they come in"); ok(Math.abs(q("#scMvVid").currentTime * 15 - 20) < 1.1, "asked just before they're found, not halfway back: " + q("#scMvVid").currentTime * 15); await shut();
          const near = [...lone(() => true), {...lone(() => true)[0]}];
          await asks(near, {cuts: new Set([16, 17]), doubts: [16, 17].map(k => ({k, who: 0, lost: false}))}, {cuts: [16 / 15, 17 / 15]}, "two cuts side by side");
          const stops = []; q("#scMvVid").currentTime = 0; for (let j = 0; j < 3; j++) { q("#scMvNextCut").click(); stops.push(Math.floor(q("#scMvVid").currentTime * 15 + 1e-6)); }
          eq(stops, [16, 17, 16], "See the next one reaches each");
          ok(Math.round(q("#scMvVid").currentTime * 15) === 16, "(2310) and stops where Swap from here begins at the new shot's first frame: " + q("#scMvVid").currentTime * 15); await shut();
          const row = document.createElement("div"); row.className = "sc-dlg-end"; row.style.width = "320px"; row.innerHTML = "Put this song on the radio…|Draw it again|Add it to a video…|Save the video…".split("|").map(t => `<button type="button" class="btn">${t}</button>`).join("");   // (2319)
          document.body.appendChild(row); const from9 = row.getBoundingClientRect().left; ok([...row.children].every(b => b.getBoundingClientRect().left >= from9 - 0.5), "a row of buttons too wide for its box goes onto a second line"); row.remove();
        }
        {   // (28 Dec, 1812) "Turn them round": all through or a part, made again each time, put back by No, and kept through Smooth and fix
          tracks.forEach(t => { t.helper = false; });
          const open2 = async () => { asLeft(); await until(() => q("#scMvMake") && q("#scMvMake").offsetParent && !q("#scMvMake").disabled && q("#scMvBody").dataset.step === "2", "the people, to turn round", 15000);
            q("#scMvMake").click(); await until(() => q("#scMvBody").dataset.step === "3" && !q("#scMvUse").disabled, "the preview, to turn round", 20000); };
          const pick = async v => { const s = q("#scMvChoose [data-round]"); s.value = v; s.dispatchEvent(new Event("change", {bubbles: true})); await until(() => q("#scMvUse").disabled, "being made again", 3000); await until(() => !q("#scMvUse").disabled, "made again", 20000); };
          const used = async () => { q("#scMvUse").click(); await until(() => q("#scDialog").hidden && S8().scene.sims[0].motion, "used", 15000); const m = S8().scene.sims[0].motion; while (S8().scene.sims[0].motion) { q("#scUndo").click(); await sleep(60); } return m; };
          await open2(); const sel = q("#scMvChoose [data-round]"), box2 = q("#scMvChoose [data-round-part]");
          eq([[...sel.options].map(o => o.textContent), sel.value, box2.offsetParent !== null], [["No", "All the way through", "For part of it"], "", false], "turning them round, not chosen");
          const plain = await used();
          await open2(); await pick("all"); const round = await used(), off = f => Math.abs(StudioScene.kit.M.wrap((round.turn[f] - plain.turn[f]) / 1000));
          ok([2, 7, 12].every(f => off(f) > 2.6), "turned right round, and Smooth and fix leaves them so: " + [2, 7, 12].map(f => off(f).toFixed(2)));
          await open2(); await pick("part"); eq([q("#scMvChoose [data-round-part]").offsetParent !== null, q("[data-round-from]").value, q("[data-round-to]").value], [true, "0.0", "0.9"], "a part of it: from where the preview is to the end");
          // (2134) times typed in are kept while the list goes past the other choices
          const to2 = q("[data-round-to]"); to2.value = ""; to2.dispatchEvent(new Event("change", {bubbles: true})); eq(q("[data-round-to]").value, "0.9", "no end given is the end");
          for (const v of ["all", "", "part"]) await pick(v);
          eq([q("[data-round-from]").value, q("[data-round-to]").value], ["0.0", "0.9"], "the times as they were");
          await pick(""); eq(q("#scMvChoose [data-round-part]").offsetParent, null, "and put away again");
          const back = await used(); eq([2, 7, 12].map(f => back.turn[f]), [2, 7, 12].map(f => plain.turn[f]), "No puts them back as they were");
        }
        // (28 Dec) knees well forward all the way through: it can't tell a slouching sitter from a squatter, so it says how to put it right, until told
        tracks.forEach(t => { t.helper = false; }); const legs = list.map(p => p.w.slice(25).map(v => [...v]));
        list.forEach(p => { [[0.1, 0.05, -0.4], [-0.1, 0.05, -0.4], [0.1, 0.45, -0.3], [-0.1, 0.45, -0.3], [0.1, 0.49, -0.26], [-0.1, 0.49, -0.26], [0.11, 0.5, -0.45], [-0.11, 0.5, -0.45]].forEach((v, k) => { p.w[25 + k] = [...v, 1]; }); });
        asLeft(); await until(() => q("#scMvMake") && q("#scMvMake").offsetParent && !q("#scMvMake").disabled && q("#scMvBody").dataset.step === "2", "the people, knees bent", 15000);
        q("#scMvMake").click(); await until(() => q("#scMvBody").dataset.step === "3" && !q("#scMvUse").disabled, "the preview, knees bent", 20000);
        ok(/If they're sitting, choose Sitting all through\./.test(q("#scCpSay").textContent), "knees bent all through: the choice for it is named");
        const told = q("#scMvChoose [data-sits]"); told.value = "stand"; told.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => !q("#scMvUse").disabled && !/choose Sitting/.test(q("#scCpSay").textContent), "not said once the player has said", 20000);
        told.value = ""; told.dispatchEvent(new Event("change", {bubbles: true})); await sleep(50);   // (what was chosen for a clip is remembered)
        q("#scMvDiscard").click(); await sleep(100);
        list.forEach((p, f) => legs[f].forEach((v, k) => { p.w[25 + k] = v; }));
        tracks.forEach(t => { delete t.helper; }); asked.length = 0;
        StudioScene.motionDialog(0);
        await until(() => q("#scMvFile"), "opened again");
        ok(!q("#scMvBody").offsetParent, "nothing carried over from the one discarded");
        // (1072) the same video chosen again: its people aren't looked for twice, and keep the numbers they had
        const MV = StudioScene.kit.MV, film = new File(parts, "A crowd.webm", {type: "video/webm", lastModified: 1}), key = ["A crowd.webm", film.size, 1].join("|");
        const bounce = f => { const p = at(f); return {...p, w: p.w.map(v => [...v]), img: p.img.map(v => [...v])}; }, aside = (p, dx) => ({...p, img: p.img.map(([x, y]) => [x + dx, y])});
        const choose = async () => { const dt = new DataTransfer(); dt.items.add(film); q("#scMvFileIn").files = dt.files; q("#scMvFileIn").dispatchEvent(new Event("change")); await until(() => q("#scMvFind").offsetParent && !q("#scMvFind").disabled && !q("#scMvFind").hidden, "the video open", 15000);
          const here = q('input[name="scMvHow"][value="page"]'); if (here && !here.checked) here.click(); };   // (never the capture helper, where this PC has one)
        {   // (2055) a file that isn't a video at all isn't called an HEVC one from a phone
          const dt = new DataTransfer(); dt.items.add(new File(["Good words, but only words"], "notes.mp4", {type: "video/mp4"})); q("#scMvFileIn").files = dt.files; q("#scMvFileIn").dispatchEvent(new Event("change"));
          await until(() => /isn't a video file\. Choose an MP4, MOV or WebM\./.test(q("#scMvSet").textContent), "said plainly", 10000);
          ok(!q("#scMvConvert"), "and no offer to convert it");
        }
        const people = async (most, few) => {   // (what the search found, told as if it had: one at `most` throughout, one at `few` for two thirds)
          const f0 = MV.found[0], N = f0.frames.length;
          for (let f = 0; f < N; f++) f0.frames[f] = [aside(bounce(f), most), ...(f < 0.67 * N ? [aside(bounce(f), few)] : [])];
          const film0 = q("#scMvVid"); q("#scMvFind").click();
          await until(() => q("#scMvBody").dataset.step === "2", "the people", 15000).catch(e => { throw new Error(`${e.message} | the box: ${q("#scMvSet").textContent.slice(0, 120)} | the film: ${film0?.error?.message || "no error"}, ${film0 === q("#scMvVid") ? "still there" : "replaced"}`); });   // (28 Dec: failed twice in 20 runs, cause not found)
          return [...q("#scMvWho").textContent.matchAll(/Followed (all|nearly|for most)/g)].map(m => m[1]);
        };
        let kept = null;   // (1111: a search that found no one isn't kept, so the button looks again; here it's caught on the way in)
        MV.found = Object.assign([], {unshift(x) { kept = x; return Array.prototype.unshift.call(this, x); }});
        await choose(); q("#scMvFind").click();
        await until(() => /No one was found/.test(q("#scMvProg").textContent) && kept, "no one in a plain film", 60000);
        eq([MV.found.length, q("#scMvFind").disabled || q("#scMvFind").hidden], [0, false], "nothing kept, and the button there to look again");
        MV.found = [kept];
        const one = await people(-0.25, 0.25);
        eq([one, MV.numbers.clip === key, MV.found.length], [["all", "for most"], true, 1], "found already, so not looked for again");
        q("#scDialog [data-sc-dlg-close]").click(); StudioScene.motionDialog(0); await until(() => q("#scMvFile"), "opened a third time");
        await choose();
        eq(await people(0.25, -0.25), ["for most", "all"], "Person 1 is still the one on the left, though the other is there for more of it now");
        // (1535, 1576) who copies whom is as it was left, when the same clip is looked at again
        const whom = () => qa("#scMvWho [data-mv-who]").map(s => s.value), first = whom(), other2 = first.slice().reverse();
        ok(first.length === 2 && first[0] !== first[1], "one of the two is the Sim's to copy: " + JSON.stringify(first));
        for (const v of ["", null]) qa("#scMvWho [data-mv-who]").forEach((s, k) => { s.value = v ?? other2[k]; s.dispatchEvent(new Event("change", {bubbles: true})); });
        eq(whom(), other2, "the other one chosen");
        q("#scDialog [data-sc-dlg-close]").click(); StudioScene.motionDialog(0); await until(() => q("#scMvFile"), "opened once more");
        await choose(); await people(0.25, -0.25);
        eq(whom(), other2, "and still chosen when the clip is opened again");
        // (1091) the capture helper with nobody in the video: the same words as the window's own search. Anything else it says is passed on
        const says = {"/api/studio/helper": {ready: true}, "/api/studio/video/part": {token: "t", id: "0123456789abcdef"}, "/api/studio/helper/start": {job: "j1"}, "/api/studio/video/drop": {gone: true}};
        let stopped = "no one was found";
        window.api = (p, b) => { const at2 = p.split("?")[0]; return at2 === "/api/studio/helper/status" ? Promise.resolve({state: "error", error: stopped}) : says[at2] ? Promise.resolve(says[at2]) : real(p, b); };
        q("#scDialog [data-sc-dlg-close]").click(); StudioScene.motionDialog(0); await until(() => q("#scMvFile"), "opened a fourth time");
        await choose();
        {   // (28 Dec 2026) the two ways say what each is best at, and there's no word of setting it up where it is
          await until(() => !q("#scMvHelpBox").hidden, "How to find them");
          ok(/Usually the most accurate.*A minute or two, longer for several people\./.test(q("#scMvHowH").textContent) && /^Quicker, and it can copy the camera's moves/.test(q("#scMvHowP").textContent), "what each way is best at");
          ok(q("#scMvHelpNone").hidden, "nothing about setting up a helper that's there");
          ok(Studio.help.some(p => p.id === q("#scMvHelpNone [data-studio-guide]").dataset.studioGuide), "and the words for a PC without it lead to a page of the guide");
        }
        const words = async () => { const how = await until(() => q('input[name="scMvHow"][value="helper"]'), "the helper's choice"); how.click(); q("#scMvProg").textContent = ""; q("#scMvFind").click(); await until(() => q("#scMvFind").disabled || q("#scMvFind").hidden || /helper/.test(q("#scMvProg").textContent), "started");
          return (await until(() => /No one was found|Couldn't use/.test(q("#scMvProg").textContent) && q("#scMvProg"), "its answer")).textContent; };
        ok(/^No one was found in that part of the video\. /.test(await words()), "nobody there, in plain words: " + q("#scMvProg").textContent);
        stopped = "the graphics card ran out of memory";
        q('input[name="scMvHow"][value="page"]').click();
        const other = await words(); ok(/^Couldn't use the capture helper: the graphics card ran out of memory\. Try again/.test(other), "another reason passed on: " + other);
        {   // (28 Dec 2026) the helper with two people: asked for as many as there are Sims, each given to one; a swap takes their places and hands along too
          let sent = null; const was = window.api, him = k => ({who: null, frames: Array.from({length: 60}, (_, j) => { const p = at(0); return {w: p.w, img: p.img.map(([x, y]) => [x + (k ? 0.2 : -0.2), y]), root: [k, 3], ...(j % 2 ? {} : {hands: {l: k}})}; })});
          window.api = (p, b) => p === "/api/studio/helper/start" ? (sent = b, Promise.resolve({job: "j2"})) : p.startsWith("/api/studio/helper/status") ? Promise.resolve({state: "done", progress: 100, what: "done", error: "", result: {fps: 30, still: true, people: [him(0), him(1)]}}) : was(p, b);
          q('input[name="scMvHow"][value="helper"]').click(); ok(/^The clearest (\d people in view are|person in view is) followed/.test(q("#scMvFollow").textContent), q("#scMvFollow").textContent);
          q("#scMvFind").click(); await until(() => q("#scMvBody").dataset.step === "2", "the helper's people", 15000);
          eq([sent.most, sent.picks, qa("#scMvWho [data-mv-who]").length, /^2 people found/.test(q("#scMvWho").textContent)], [Math.min(6, S8().scene.sims.filter(s => s.kind !== "pet").length), undefined, 2, true], "both of them there");
          q(".sc-swaprow").closest("details").open = true; q("#scSwap").click(); await sleep(50);
          ok(/^Swapped 1 and 2/.test([...document.querySelectorAll("#toast .toast")].at(-1).textContent), "swapped");
          window.api = was; q("#scMvBack").click(); await until(() => q("#scMvBody").dataset.step === "1", "back at the part");
        }
        {   // (1152) Set start here past the part's end moves the part there, as long as it was; Set end here before its start the same
          const v = q("#scDialog video"), put = async (el, x) => { el.value = x; el.dispatchEvent(new Event("input", {bubbles: true})); await sleep(30); }, A = q("#scTrimA"), B = q("#scTrimB"), now = () => [A, B].map(x => Math.round(10 * x.value) / 10);
          const go = async t => { v.pause(); v.currentTime = t; await until(() => !v.seeking && Math.abs(v.currentTime - t) < 0.05, "the video there"); };
          await put(A, 0); await put(B, 0.4); await go(0.9); q("#scTrimIn").click(); eq(now(), [0.9, 1.3], "the start past the part's end");
          await go(0.5); q("#scTrimOut").click(); eq(now(), [0.1, 0.5], "the end before the part's start");
          await go(0.2); q("#scTrimIn").click(); eq(now(), [0.2, 0.5], "within the part, only the start moves");
          await put(B, 0.9); await put(A, 0.4); await go(0.4); q("#scTrimOut").click(); eq(now(), [0, 0.5], "(1207) the end at the part's own start: the part goes there, as long as it was");
          await put(B, 1.3); await put(A, 0.8); await go(1.1); q("#scTrimIn").click(); eq(+(now()[1] - now()[0]).toFixed(1), 0.5, "and the start a hair before its end");
          // (1202) a part cut short by the video's end says so, and the message goes at the next change to the part
          const short = () => [...document.querySelectorAll("#toast .toast")].filter(t => /^The part is shorter now/.test(t.dataset.msg || t.textContent)).length;
          const all = Math.floor(10 * v.duration) / 10; await put(A, 0); await put(B, all - 1); await go(all - 1.1); q("#scTrimIn").click(); eq(short(), 1, `said to be shorter: ${now()} of ${all}`);
          await put(A, 0.1); eq(short(), 0, "gone once the part is changed again");
          // (1279) a scrap of a part, and one that couldn't move, are said
          const tell = () => [...document.querySelectorAll("#toast .toast")].map(t => t.dataset.msg || t.textContent).filter(t => /part/.test(t)).join();
          await put(A, 0); await put(B, 1.3); await go(0.9); q("#scTrimIn").click(); ok(/^The part is only 0\.4 seconds long now\. Set its end later/.test(tell()), tell());
          await put(B, all); await put(A, all - 1.2); await go(v.duration - 0.1); q("#scTrimIn").click(); const at1 = now(); ok(tell(), "said: " + at1);
        }
      } finally { window.api = real; S3View.able = able; q("#scDialog [data-sc-dlg-close]")?.click(); await closeScene(); }
    });

    // ---- stage 9 (8.61): Make for the game
    const answer9 = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
    async function maker9(kind, routes, run) {   // (Make for the game at one kind, its requests answered by routes: {path: answer or function of the request})
      const realFetch = window.fetch, realCap = Element.prototype.setPointerCapture;
      window.fetch = (u, o, ...a) => { const path = String(u).split("?")[0]; if (!(path in routes)) return realFetch(u, o, ...a); const r = routes[path]; return answer9(typeof r === "function" ? r(o?.body ? JSON.parse(o.body) : null) : r); };
      Element.prototype.setPointerCapture = function () {};   // (made-up pointers can't be held)
      try {
        q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function" && q(`#studioMaker [data-mk-kind="${kind}"]`), "Make for the game");
        q(`#studioMaker [data-mk-kind="${kind}"]`).click();
        await run(StudioMaker.state);
      } finally {
        window.fetch = realFetch; Element.prototype.setPointerCapture = realCap;
        if (window.StudioMaker) { StudioMaker.state.paintOn = false; StudioMaker.state.dirty = false; }
        if (q("#mkClose")) { q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    }
    const change9 = (el, v, ...types) => { el.value = v; for (const t of types.length ? types : ["change"]) el.dispatchEvent(new Event(t, {bubbles: true})); };
    await check("plan 127, 133, 134: the picture laid on an item is used whole, moved without re-reading it, and let go of after the wheel", async () => {
      const grey = btoa(String.fromCharCode(...new Uint8Array(16 * 16 * 4).fill(128))), sent = [];
      await maker9("walls", {"/api/studio/make/items.json": {items: [{key: "w1", label: "Blue wallpaper", who: "", file: "", what: "wall"}], total: 1},
        "/api/studio/make/plan": {textures: [{label: "wall", size: [512, 1024], tids: []}], sizes: [[512, 1024]], what: "wall", ages: [], tested: true, cost: 5, from: "the game"},
        "/api/studio/make/preview": b => { sent.push(b.recipe.textures[0].layer); return {pictures: [{index: 0, w: 16, h: 16, rgba: grey}]}; }}, async M => {
        (await until(() => q('[data-mk-item="w1"]'), "the wallpaper")).click();
        await until(() => M.plan && M.pics && q("#mkTools .mk-sect"), "the editor");
        // a picture kept small for the screen, with the whole one beside it: the whole one is what's laid on
        const one = c => { const v = Object.assign(document.createElement("canvas"), {width: 8, height: 8}), g = v.getContext("2d"); g.fillStyle = c; g.fillRect(0, 0, 8, 8); return v; };
        const small = one("#ff0000"); small.full = one("#0000ff");
        M.recipes[0].picture = {img: small, x: 50, y: 50, scale: 100, opacity: 100};
        const lay = StudioMaker.layerOf(M.recipes[0], 0), px = lay.getContext("2d").getImageData(lay.width / 2, lay.height / 2, 1, 1).data;
        ok(px[2] > 200 && px[0] < 50, "127: the whole picture, not the small one");
        const real = HTMLCanvasElement.prototype.toDataURL; let made = 0;
        HTMLCanvasElement.prototype.toDataURL = function (...a) { made++; return real.apply(this, a); };
        try {
          const a = StudioMaker.recipeOut().textures[0]; M.recipes[0].colour = "#123456"; const b = StudioMaker.recipeOut().textures[0];
          eq([made, a.layer === b.layer, b.colour], [1, true, "#123456"], "134: a new colour doesn't make the layer's picture again");
          M.recipes[0].picture.scale = 60;
          const c = StudioMaker.recipeOut(true).textures[0].layer, im = new Image(); im.src = c; await im.decode();
          eq([im.naturalWidth, im.naturalHeight], [64, 128], "134: sent small while something moves");
          im.src = StudioMaker.recipeOut().textures[0].layer; await im.decode();
          ok(im.naturalHeight > 128 && made === 3, "and whole once it's still");
        } finally { HTMLCanvasElement.prototype.toDataURL = real; }
        M.placing = true; const flat = q("#mkFlat"), where = () => [M.recipes[0].picture.x, M.recipes[0].picture.y], was = where();
        flat.dispatchEvent(new WheelEvent("wheel", {bubbles: true, cancelable: true, deltaY: -100}));
        ok(M.recipes[0].picture.scale > 60, "the wheel sizes it");
        flat.dispatchEvent(new PointerEvent("pointermove", {bubbles: true, clientX: 500, clientY: 300}));
        eq(where(), was, "133: the mouse moved after the wheel leaves it where it is");
        await until(() => !M.wheeling, "the wheel done"); M.placing = false;
      });
    });

    await check("plan 269, 277: furniture from sizes shows its finishes in 3D, says a size was changed, and keeps its place", async () => {
      const real = window.f3dTex, asked = [];
      window.f3dTex = id => Promise.resolve({w: 1, h: 1, rgba: new Uint8Array(id === "tex-ash" ? [20, 200, 20, 255] : [200, 20, 20, 255])});
      const info = {kinds: [{key: "endtable", label: "End table", height: 80}], finishes: [["floor_ash", "Ash"], ["floor_oakdark", "Oak dark"]], bases: ["four", "pedestal", "solid"],
                    sizes: {width: [30, 98], depth: [30, 98], top: [2, 8], leg: [3, 12]}, price: [10, 5000], tested: true};
      try {
        await maker9("tables", {"/api/studio/tables.json": info,
          "/api/studio/tables/shape": b => { asked.push(b); return {tiles: 1, boxes: [["frame", -0.1, -0.1, 0, 0.1, 0.1, 0.76], ["top", -0.4, -0.4, 0.76, 0.4, 0.4, 0.8]], looks: {top: b.top_finish === "floor_ash" ? "tex-ash" : "tex-oak", frame: "tex-oak"}}; },
          "/api/studio/tables/check": {ok: true, problems: [], size: 30720, resources: 21, height: 80, cost: 1000, tested: true}}, async M => {
          await until(() => q("#mkTb3d"), "the 3D view");
          change9(q('[data-tb="top_finish"]'), "floor_ash");
          const at = (cv, x, y) => [...cv.getContext("2d").getImageData(x, y, 1, 1).data];
          await until(() => { const p = at(q('[data-look="top_finish"]'), 12, 12); return p[1] > 150 && p[0] < 60; }, "the finish beside its list");
          ok(asked.some(b => b.top_finish === "floor_ash"), "the finish asked for by name");
          const cv = q("#mkTb3d"), px = cv.getContext("2d").getImageData(0, 0, cv.width, cv.height).data; let green = 0;
          for (let i = 0; i < px.length; i += 4) if (px[i + 1] > 150 && px[i] < 60) green++;
          ok(green > 3000, `the top wears it in 3D (${green} points)`);
          const yaw = M.tb.yaw; key("ArrowRight", cv); ok(M.tb.yaw > yaw, "the arrow keys turn it");
          change9(q('[data-tb="width"]'), "150");
          eq(q("#mkTbFit").textContent, "Width takes 30 to 98 cm, so it's 98.", "a size it can't take is said");
          change9(q('[data-tb="width"]'), "60"); eq(q("#mkTbFit").textContent, "", "and gone with a size it can");
          const pane = q(".mk-tables"); pane.style.height = "160px"; pane.style.overflow = "auto"; pane.scrollTop = 120;
          let shown = null; const scroll = Element.prototype.scrollIntoView; Element.prototype.scrollIntoView = function () { shown = this.textContent; };
          try { q("#mkTbCheck").click(); await until(() => /Checked: 21 parts/.test(q(".mk-tb-form").textContent), "the check's answer"); await until(() => shown, "the answer brought into view"); }
          finally { Element.prototype.scrollIntoView = scroll; }
          ok(/Checked: 21 parts/.test(shown), "the answer is what's shown: " + shown);
        });
      } finally { window.f3dTex = real; }
    });

    await check("plan 135: the photo-to-3D model isn't offered where it can't run", async () => {
      const info = {height: [5, 200], detail: [200, 2000], width: [2, 100], price: [10, 5000], tested: false, model: {here: false, offered: true, mb: 514, job: {state: "idle"}}};
      const had = Object.getOwnPropertyDescriptor(navigator, "gpu");
      Object.defineProperty(navigator, "gpu", {configurable: true, value: {requestAdapter: async () => null}});
      try {
        await maker9("decor", {"/api/studio/decor.json": info}, async () => {
          await until(() => q("#mkDcNoModel"), "said why not");
          ok(!q("#mkDcModel") && !qa('[data-dc="way"] option').some(o => o.value === "model"), "no download and no choice of it");
        });
      } finally { delete navigator.gpu; if (had) Object.defineProperty(navigator, "gpu", had); }
    });

    await check("hair from a photo: the download said first, the photo read here, made, looked at and checked", async () => {
      let info = {kit: {offered: true, here: false, gb: 4, disk_gb: 4.3, getting: {state: "idle"}}, job: {state: "idle"}, tested: false}, sent = null, got = [];
      const job = "0123456789abcdef", png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
      const cv = Object.assign(document.createElement("canvas"), {width: 400, height: 500}), g = cv.getContext("2d"); g.fillStyle = "#964"; g.fillRect(0, 0, 400, 500);
      const file = new File([await new Promise(r => cv.toBlob(r))], "me.png", {type: "image/png"});
      const L = Array.from({length: 478}, (_, i) => ({x: .5 + .1 * Math.cos(i), y: .4 + .12 * Math.sin(i)})); [[468, .45, .38], [473, .55, .38], [1, .5, .43], [61, .46, .47], [291, .54, .47]].forEach(([i, x, y]) => { L[i] = {x, y}; });
      const SS = window.StudioScene, was = [SS.findFaces, SS.kit.segModel, SS.hairReading.guessSex, SS.hairReading.hairLooksReady];
      SS.findFaces = async () => [{L}]; SS.hairReading.guessSex = async () => null; SS.hairReading.hairLooksReady = async () => ({model: false});
      SS.kit.segModel = async () => ({segment: () => { const m = new Uint8Array(65536); for (let y = 60; y < 150; y++) m.fill(1, y * 256 + 90, y * 256 + 166); return {categoryMask: {width: 256, height: 256, getAsUint8Array: () => m, close() {}}, close() {}}; }});
      try {
        await maker9("photohair", {"/api/studio/photohair.json": () => info, "/api/studio/photohair/view.json": {png}, "/api/studio/photohair/get": () => { info = {...info, kit: {...info.kit, getting: {state: "running", progress: .5}}}; return {getting: info.kit.getting}; },
          "/api/studio/photohair/start": b => { sent = b; info = {...info, job: {state: "done", job, progress: 100, what: "done", notes: []}}; return {job}; },
          "/api/studio/photohair/check": b => { got.push(b); return {ok: true, problems: [], size: 5e6, ages: [72, 16], colour: "brown", triangles: 1800}; }}, async () => {
          await until(() => q("#phGet"), "the download offered");
          ok(/4 GB/.test(q("#phGet").textContent) && !q("#phFile"), "its size on the button, and nothing else to do yet");
          q("#phGet").click(); await until(() => /50%/.test(q("#phKit").textContent), "how far it is"); ok(q("#phStopGet"), "it can be stopped");
          info = {...info, kit: {...info.kit, here: true, getting: {state: "done"}}}; await until(() => q("#phFile"), "here");
          const Z = StudioPhotoHair.state; await StudioPhotoHair.open(file); await until(() => q("#phMake"), "read");
          ok(q("#phMake").disabled && /Choose who it's for first/.test(q(".mk-photohair").textContent), "says what's missing");
          q('[data-ph-sex="1"]').click(); change9(q("#phKind"), "wavy"); ok(!q("#phMake").disabled, "ready");
          q("#phMake").click(); await until(() => q("#phView"), "the hair");
          eq([sent.sex, sent.kind, sent.up, sent.marks.length, sent.again], [1, "wavy", false, 5, undefined], "what was asked");
          for (const k of ["photo", "hair", "what"]) { const im = new Image(); im.src = sent[k]; await im.decode(); eq([im.width, im.height], [1024, 1024], `the ${k} picture`); }
          eq(sent.marks[0].map(v => Math.round(v / 10)), [47, 45], "the first eye where it is in the square");
          change9(q("#phKind"), "curly"); ok(/Make it again to see/.test(q(".mk-photohair").textContent), "a change says it isn't made yet");
          q("#phMake").click(); await until(() => sent.kind === "curly" && !Z.job && !Z.busy && /curly/.test(Z.madeAs), "made again"); eq(sent.again, job, "from the same shape");
          ok(q("#phPut").disabled, "not in the game until it's been tried there");
          info = {...info, tested: true}; Z.info = info; q('[data-ph-sex="1"]').click(); ok(!q("#phPut").disabled && !/can't go in the game/.test(q(".mk-photohair").textContent), "and then it can");
          q("#phCheck").click(); await until(() => /Checked: 5 MB, for adults and elders/.test(q(".mk-tb-form").textContent), "checked"); eq(got[0].job, job, "that hair");
          // (2324) left while a hair is being made: nothing's asked, and it's here again on coming back, with its photo
          const realAsk = window.ask; let asked = 0; window.ask = async () => { asked++; return true; };
          try {
            info = {...info, job: {state: "running", job, progress: 40, what: "fit", notes: []}}; Z.job = job;
            const leave = async () => { q("#mkHome").click(); await until(() => q('#studioMaker [data-mk-kind="photohair"]'), "the kinds"); }, back = async what => { q('#studioMaker [data-mk-kind="photohair"]').click(); await until(() => q(".mk-photohair") && what(), "back again"); };
            await leave(); eq(asked, 0, "no question: nothing is lost");
            await back(() => q("#phStop")); ok(StudioPhotoHair.state === Z && q("#phPhoto") && /40%/.test(q(".mk-tb-form").textContent), "still being made, with its photo and Stop");
            await leave(); info = {...info, job: {...info.job, state: "done", progress: 100, unseen: true}};
            await back(() => q("#phView") && !Z.job); eq(Z.made, job, "done meanwhile: shown");
            // a page that knows nothing of it (the tracker opened again) shows it too, without the photo
            await leave(); eq(asked, 1, "a finished one does ask"); info = {...info, job: {...info.job, state: "running", progress: 70}};
            await back(() => q("#phStop")); ok(StudioPhotoHair.state !== Z && !q("#phPhoto") && /70%/.test(q(".mk-tb-form").textContent), "one it didn't start");
            info = {...info, job: {...info.job, state: "done"}}; await until(() => q("#phView") && q("#phCheck") && !q("#phCheck").disabled, "it can be named, checked and put in");
            await leave(); info = {...info, job: {...info.job, unseen: false}};
            await back(() => q("#phFile")); await sleep(100); ok(!q("#phView") && !StudioPhotoHair.state.job, "one already looked at isn't shown again");
            await leave(); info = {...info, job: {state: "error", job, progress: 40, what: "fit", error: "there isn't enough hair in the photo to go by", notes: [], unseen: true}};   // (2328)
            await back(() => /Couldn't make the hair: there isn't enough hair/.test(q(".mk-tb-form").textContent)); ok(q("#phFile") && !q("#phFile").disabled && !StudioPhotoHair.state.job, "and another photo can be opened");
            let n = asked; await leave(); eq(asked, n, "(2329) nothing to lose, so nothing's asked");
            info = {...info, job: {state: "running", job, progress: 5, what: "load", notes: []}}; await back(() => q("#phStop"));
            info = {...info, job: {...info.job, state: "stopped"}}; await until(() => !q("#phStop"), "stopped");
            n = asked; await leave(); eq(asked, n, "(2329) nor after Stop"); await back(() => q("#phFile"));
          } finally { window.ask = realAsk; }
        });
      } finally { [SS.findFaces, SS.kit.segModel, SS.hairReading.guessSex, SS.hairReading.hairLooksReady] = was; }
    });

    // The Lot maker with an empty 3 x 3 home lot open, its requests answered by routes (more: {path start: answer or function})
    const OFFER9 = {tested: true, things: [{key: "Base/00000001/20", kind: "door", name: "Plain Door", cost: 100}, {key: "Base/00000001/21", kind: "stairs", name: "Straight Stairs", stairs: "straight", cost: 900, parts: [[0, 0], [0, 1]], dir: 2},
      {key: "Base/00000001/40", kind: "thing", name: "Dialectric Range", what: "Stove value", cost: 1400, group: "Appliances"}, {key: "Base/00000001/50", kind: "thing", name: "Comfy Sofa", group: "Comfort", cost: 1500}]};
    async function lots9(routes, run, opts = {}) {
      const realFetch = window.fetch, realAsk = window.ask, asked = [], got = [];
      const all = {"/api/studio/lots/things.json": OFFER9, "/api/studio/lots/thingpic.json": {png: ""}, "/api/studio/lots/preview": {picture: "", ground: []}, "/api/studio/lots/keep": {id: "0123456789abcdef"}, ...routes};
      window.fetch = (u, o, ...a) => { const k = Object.keys(all).find(x => String(u).startsWith(x)); if (!k) return realFetch(u, o, ...a); got.push(String(u)); const r = all[k]; return answer9(typeof r === "function" ? r(o?.body ? JSON.parse(o.body) : null) : r); };
      window.ask = async o => { asked.push(o); return false; };
      try {
        await Studio.lots({}); await until(() => window.StudioLots?.state.loaded, "the Lot maker");
        const L = StudioLots.state;
        Object.assign(L, {sizes: [["home", 30, 30], ["home", 40, 40], ["home", 20, 30]].map(([kind, width, depth]) => ({kind, width, depth})), err: "", tested: true, roomsTested: true, upstairsTested: true, thingsTested: true,
          walls: [{guid: "2cd905d3", name: "Paint"}], floors: [{guid: "8d5b8978", name: "Carpet"}], wall: "2cd905d3", floor: "8d5b8978"});
        if (!opts.home) {
          q(`#studioLots [data-lm-start="${opts.start || "empty"}"]`).click(); await until(() => q("#lmPlan"), "the plan");
          q('#studioLots [data-lm-size="30x30"]').click(); await until(() => L.pt, "drawn");
        }
        await run(L, asked, got);
      } finally { window.ask = realAsk; if (window.StudioLots) { StudioLots.state.planId = null; await StudioLots.close(); } window.fetch = realFetch; }
    }
    const room9 = (L, lev, x0, y0, x1, y1) => {   // (a walled room on tiles x0..x1, y0..y1)
      const u = L.up[lev], W = [L.wall, L.wall];
      for (let x = x0; x <= x1; x++) { u.segs.set(`${x},${y0},h`, W); u.segs.set(`${x},${y1 + 1},h`, W); for (let y = y0; y <= y1; y++) u.tiles.set(`${x},${y}`, L.floor); }
      for (let y = y0; y <= y1; y++) { u.segs.set(`${x0},${y},v`, W); u.segs.set(`${x1 + 1},${y},v`, W); }
    };

    await check("plan 266, 267, 268: the tools keep their places, and Things is chosen from pictures by name or group, over the plan", async () => {
      await lots9({"/api/studio/lots/thingpic.json": {png: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="}}, async (L, asked, got) => {
        const at = s => { const r = q(s).getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; };
        const tool = '#studioLots [data-lm-tool="room"]', was = [at(tool), at("#lmPlan")];
        room9(L, 0, 12, 6, 17, 13); room9(L, 1, 12, 6, 17, 13); room9(L, 2, 12, 6, 17, 13);
        q('#studioLots [data-lm-tool="things"]').click(); await until(() => q("#lmThing"), "the things");
        eq(qa("#studioLots [data-lm-level]").length, 4, "four storeys to choose from");
        eq([at(tool), at("#lmPlan")], was, "the tools and the plan are where they were");
        q('[data-lm-pick="thing"]').click(); await until(() => q("#lmPicker"), "the picker");
        const box = q("#lmPicker").getBoundingClientRect(), plan = q(".lm-plan").getBoundingClientRect();
        ok(box.width > plan.width * 0.8 && Math.abs(q(".lm-plan").getBoundingClientRect().left - plan.left) < 1, `as wide as the plan (${Math.round(box.width)} of ${Math.round(plan.width)})`);
        eq(qa("#lmPicker [data-lm-pgroup]").map(b => b.textContent), ["All", "Stairs", "Doors", "Appliances", "Comfort"], "its groups");
        await until(() => qa("#lmPicker img[src]").length === 4, "a picture of each");
        ok(got.some(u => /thingpic\.json\?.*key=Base%2F00000001%2F40/.test(u)), "asked for by the thing's key");
        const f = q("#lmPickFind"); f.value = "stove"; f.dispatchEvent(new Event("input", {bubbles: true}));
        eq(qa("#lmPicker [data-lm-pguid]").map(b => b.dataset.lmPguid), ["Base/00000001/40"], "found by what it is, as well as its name");
        q("#lmPicker [data-lm-pguid]").click();
        eq([L.thingKey, q("#lmThing").value, !!q("#lmPicker")], ["Base/00000001/40", "Base/00000001/40", false], "a click chooses it");
        const px = t => { L.things = [{key: t, kind: "thing", x: 13, y: 8, dir: 4, level: 0}]; L.hover = null; dispatchEvent(new Event("resize")); };
        const mid = () => { const cv = q("#lmPlan"), d = devicePixelRatio || 1; return [...cv.getContext("2d").getImageData((L.pt * 14.5) * d | 0, (L.pt * 9.5) * d | 0, 1, 1).data].slice(0, 3).join(); };
        px("Base/00000001/40"); await sleep(250); const stove = mid(); px("Base/00000001/50"); await sleep(250);
        ok(stove !== mid(), "a stove and a sofa aren't the same colour on the plan: " + stove);
      });
    });

    await check("plan 269, 270, 240: answers and the floor plan's tools are where they're seen", async () => {
      await lots9({"/api/studio/lots/check": {ok: true, problems: [], resources: 12, size: 20480}}, async L => {
        room9(L, 0, 12, 6, 17, 13); q(".lm-right").scrollTop = 9999; q("#lmCheck").click();
        await until(() => q("#lmChecked"), "the check's answer");
        const side = q(".lm-right").getBoundingClientRect(), a = q("#lmChecked").getBoundingClientRect();
        ok(a.top >= side.top && a.bottom <= side.bottom + 1, `in view (${Math.round(a.top)} in ${Math.round(side.top)} to ${Math.round(side.bottom)})`);
        ok(q("#lmBringFold").compareDocumentPosition(q("#lmName")) & Node.DOCUMENT_POSITION_PRECEDING, "an empty lot has its size and name first");
      });
      await lots9({}, async () => {
        eq(q(".lm-side").firstElementChild.id, "lmBringFold", "from a floor plan, its tools come first");
        eq(q("#lmBringFold h4").textContent, "Floor plan picture", "the picture before the rest");
      }, {start: "plan"});
      await lots9({"/api/studio/lots/health.json": {lots: [{id: 1, name: "10 Oak Street", missing: [], things: 5, reach: {judged: true, shut: []}}], middle: 5}}, async L => {
        await StudioLots.close(); await StudioLots.open({lot: {id: 1, name: "10 Oak Street"}, check: true});
        await until(() => /Nothing found on 10 Oak Street/.test(q("#lmHealth")?.textContent || ""), "the lot checked");
        ok(q("#lmHealth").compareDocumentPosition(q(".lm-starts")) & Node.DOCUMENT_POSITION_FOLLOWING, "opened to check a lot, that comes before Start a lot");
      }, {home: true});
    });

    await check("plan 271, 272, 274: where stairs come out, what Walk check still says, and names the game can't show", async () => {
      await lots9({}, async (L, asked) => {
        room9(L, 0, 10, 4, 17, 13); room9(L, 1, 10, 4, 17, 13);
        q('#studioLots [data-lm-tool="things"]').click(); await until(() => q("#lmThing"), "the things");
        L.thingDir = 4; change9(q("#lmThing"), "Base/00000001/21");
        const cv = q("#lmPlan"), r = cv.getBoundingClientRect(), d = devicePixelRatio || 1;
        const look = (x, y) => [...q("#lmPlan").getContext("2d").getImageData((L.pt * (x + 1.5)) * d | 0, (L.pt * (y + 1.5)) * d | 0, 1, 1).data].slice(0, 3);
        const was = look(13, 6);
        cv.dispatchEvent(new PointerEvent("pointermove", {bubbles: true, clientX: r.left + L.pt * 14.5, clientY: r.top + L.pt * 11.5}));
        const now = look(13, 6);
        ok(now[2] > now[0] && String(now) !== String(was), `the tile upstairs they come out on is marked (${was} then ${now})`);
        q("#lmPut").click(); await until(() => asked.length === 1, "the question", 60000);   // (a real check of the lot, and the first reads the game's whole catalogue: 8 s, 29 Dec 2026)
        ok(/Walk check: 2 rooms have no door yet, and upstairs has no stairs yet/.test(asked[0].html), asked[0].html);
        const n = q("#lmName"), type = v => { n.value = v; n.dispatchEvent(new Event("input", {bubbles: true})); return q("#lmNameSay").hidden ? "" : q("#lmNameSay").textContent; };
        q("#lmZoomIn").click(); q("#lmZoomIn").click(); q("#lmZoomIn").click(); q("#lmZoomIn").click();
        const wrap = q("#lmPlanWrap"), press = (ty, x, y, btn, held) => q("#lmPlan").dispatchEvent(new PointerEvent(ty, {bubbles: true, cancelable: true, pointerId: 1, pointerType: "mouse", button: btn, buttons: held, clientX: x, clientY: y}));
        wrap.scrollLeft = wrap.scrollTop = 100; press("pointerdown", 500, 400, 1, 4); press("pointermove", 460, 370, -1, 4);
        eq([wrap.scrollLeft, wrap.scrollTop], [140, 130], "the middle button pans the plan"); press("pointerup", 460, 370, 1, 0);
        press("pointermove", 400, 300, -1, 0); eq([wrap.scrollLeft, wrap.scrollTop], [140, 130], "until it's let go");
        ok(/can't show “é”/.test(type("Café")), "an accent is said as it's typed"); eq(type("Cafe"), "", "and gone without it");
        ok(/Start the name/.test(type("(Home)")), "how a name can start");
        const e = q("#lmDesc"); e.value = "It’s ours"; e.dispatchEvent(new Event("input", {bubbles: true}));
        ok(!q("#lmDescSay").hidden && /“’”/.test(q("#lmDescSay").textContent), "the description too");
      });
    });

    await check("715, 717, 720: upstairs shows while things are placed, a door on its way to a wall isn't wrong yet, and a new size on a slope says so", async () => {
      const steep = [...Array(1600)].map((_, i) => [i % 40, i / 40 | 0]), wrong = "Couldn't show it: the ground under some of it rises more than about a metre, too steep to level. Build on a flatter part of the lot.";
      let says = {error: wrong, ground: steep};
      await lots9({"/api/studio/lots/preview": () => StudioLots.state.w === 40 ? says : {picture: "", ground: []}}, async L => {
        q('#studioLots [data-lm-tool="things"]').click(); await until(() => L.offer, "the things");
        room9(L, 0, 4, 4, 9, 9); change9(q("#lmThing"), "Base/00000001/20");
        const over = () => {   // (the dashed lines drawn as the pointer moves over the middle of the room)
          const cv = q("#lmPlan"), r = cv.getBoundingClientRect(), g = cv.getContext("2d"), was = g.setLineDash; let n = 0;
          g.setLineDash = function (d) { n += d.length > 0; return was.call(this, d); };
          cv.dispatchEvent(new PointerEvent("pointermove", {bubbles: true, clientX: r.left + L.pt * 7.5, clientY: r.top + L.pt * 7.5}));
          delete g.setLineDash; return n;
        };
        const none = over(); ok(!q("#lmPlanNote").classList.contains("sc-err"), "no red message on the way to a wall");
        room9(L, 1, 5, 5, 7, 7); eq(over() - none, 1, "the walls upstairs, dashed"); L.up[1].segs.clear(); L.up[1].tiles.clear();
        q('#studioLots [data-lm-size="40x40"]').click(); await until(() => /too steep/.test(q("#lmPlanNote").textContent), "the slope said");
        ok(/36 tiles of the ground floor are now on ground too steep to build on/.test(q("#lmPlanNote").textContent), q("#lmPlanNote").textContent);
        eq([L.err, L.ground.size, q("#lmWorth")?.textContent], ["", 1600, "Worked out once nothing's on ground too steep"], "(975) said once, with the ground dark and To move in still there");
        // (1007) no one tile too steep, only the building's ends: those are shown dark, and the words follow the plan without the red ones
        const again = async (x, more, till, what) => {   // (a tile of floor laid at x, 2, and what the tracker says of it)
          says = more; L.ground.clear(); q('#studioLots [data-lm-tool="floor"]').click();
          for (const t of ["pointerdown", "pointermove", "pointerup"]) { const cv = q("#lmPlan"), r = cv.getBoundingClientRect(); cv.dispatchEvent(new PointerEvent(t, {bubbles: true, pointerId: 1, button: t === "pointermove" ? -1 : 0, buttons: t === "pointerup" ? 0 : 1, clientX: r.left + L.pt * (x + 1.5), clientY: r.top + L.pt * 13.5})); }
          await until(till, what);
        };
        await again(12, {error: wrong, ground: [], steep: [[20, 20], [21, 20]]}, () => L.under.size === 2, "the building's own tiles");
        eq([L.err, L.ground.size, (q("#lmPlanNote").textContent.match(/too steep/g) || []).length], ["", 0, 1], "said once still");
        const px = (x, y) => [...q("#lmPlan").getContext("2d").getImageData(Math.round(L.pt * (x + 1.5)), Math.round(L.pt * (y + 1.5)), 1, 1).data];
        ok(px(19, 19)[0] > px(19, 19)[1] && px(22, 22)[0] < px(22, 22)[1], `those tiles in red (${px(19, 19)}), the grass beside them not (${px(22, 22)})`);
        ok(/shown in red on the ground floor.s plan\. Build that part somewhere else, or Undo/.test(q("#lmPlanNote").textContent) && !/Select/.test(q("#lmPlanNote").textContent), q("#lmPlanNote").textContent);
        ok(/Drawn once nothing's on ground too steep/.test(q("#studioLots").textContent), "the picture's place says why it's empty");
        // (1034) another tool leaves the words up while the red is there. Walls with no floor are shown by the wall
        q('#studioLots [data-lm-tool="erase"]').click();
        ok(/too steep/.test(q("#lmPlanNote").textContent), "the words stay with the red: " + q("#lmPlanNote").textContent);
        const S2 = L, walls = [[3, 25], [4, 25], [5, 25]], sg = [...L.up[0].segs.values()][0];
        for (const [x, y] of walls) S2.up[0].segs.set(`${x},${y},h`, sg);
        const red = (x, y) => { const p = [...q("#lmPlan").getContext("2d").getImageData(Math.round(L.pt * (x + 1.5)), Math.round(L.pt * (y + 1)), 1, 1).data]; return p[0] > p[1] + 60; };
        await again(24, {error: wrong, ground: [], steep_corners: [[15, 35]]}, () => L.underWalls.length === 2, "the walls either side of that corner");
        eq([[3, 4, 5].map(x => red(x, 25)), /^Some of the ground floor's walls are now on ground too steep to build on, shown in red/.test(q("#lmPlanNote").textContent)], [[false, true, true], true], "the walls in red, and said: " + q("#lmPlanNote").textContent);
        await again(20, {picture: "", ground: []}, () => !L.steep, "put right");
        eq([/too steep/.test(q("#lmPlanNote").textContent), L.under.size, L.err], [false, 0, ""], "and the words go");
        // (1058) the refusal without a new size says where to look; a preview that fails leaves nothing red behind
        await again(18, {error: wrong, ground: [], steep: [[20, 20]]}, () => L.under.size === 1, "refused again");
        ok(/on a flatter part of the lot\. It's shown in red on the ground floor's plan\.$/.test(L.err), L.err);
        L.steepWords = "Some of it"; says = null; q('#studioLots [data-lm-tool="floor"]').click();
        await again(16, null, () => /^Couldn't show it/.test(L.err) && !L.steep, "the preview failing");
        eq([L.under.size, L.underWalls.length, L.steepWords], [0, 0, ""], "nothing said or shown of the ground before");
      });
    });
    await check("1314, 1315: a lot that can't go in says why before asking, and Clear and a new size leave Foundation as it was", async () => {
      let says = {ok: false, problems: ["it has 3,680 tiles of floor in all. Take some floor out, then try again."]};
      await lots9({"/api/studio/lots/check": () => says}, async (L, asked) => {
        room9(L, 0, 12, 6, 17, 13);
        q("#lmPut").click(); await until(() => /^Not ready: it has 3,680 tiles/.test(q("#lmAnswer")?.textContent || ""), "why it can't go in");
        eq(asked.length, 0, "not asked about first"); eq(L.busy, false, "ready to try again");
        says = {error: "Couldn't check it: the disk is full."}; L.check = null;
        q("#lmPut").click(); await until(() => /disk is full/.test(q("#studioLots").textContent), "a check that fails"); eq(asked.length, 0, "nothing asked then either");
        says = {ok: true, problems: [], resources: 12, size: 20480}; L.check = null; L.err = "";
        q("#lmPut").click(); await until(() => asked.length === 1, "one that can go in is asked about");
        const s = q("#lmBase"); s.value = "brick"; s.dispatchEvent(new Event("change", {bubbles: true}));
        q("#lmClear").click(); eq([L.base, L.up[0].segs.size, q("#lmBase").value], ["brick", 0, "brick"], "Clear leaves Foundation");
        q('#studioLots [data-lm-size="40x40"]').click(); await until(() => L.w === 40, "the new size"); eq(L.base, "brick", "and so does a new size");
      });
    });
    await check("plan 273, 278: a new size keeps a plan that fits with its roofs and things, and a new lot starts without the last one's price", async () => {
      await lots9({"/api/studio/lots/things.json": () => StudioLots.state.w === 40 ? {tested: true, things: OFFER9.things.slice(0, 3)} : OFFER9}, async (L, asked) => {
        q('#studioLots [data-lm-tool="things"]').click(); await until(() => L.offer, "the things");
        room9(L, 0, 4, 4, 9, 9); L.roofs = [[4, 4, 9, 9, "gable", 0]]; L.things = [{key: "Base/00000001/40", kind: "thing", x: 5, y: 5, dir: 4, level: 0}, {key: "Base/00000001/50", kind: "thing", x: 7, y: 7, dir: 4, level: 0}];
        q('#studioLots [data-lm-size="40x40"]').click(); await until(() => L.things.length === 1, "the sofa left off");
        eq([L.w, L.roofs[0].slice(0, 4), L.things[0].x, L.things[0].y, L.up[0].tiles.has("9,14"), asked.length], [40, [9, 14, 14, 19], 10, 15, true, 0], "all of it moved together, nothing asked");
        ok(/1 door, window or thing can't go on a lot of this size, so it was left off/.test(q("#lmPlanNote").textContent), q("#lmPlanNote").textContent);
        eq(qa("#studioLots [data-lm-size].on").map(b => b.getAttribute("aria-pressed")), ["true"], "one size lit, the one it is");
        q("#lmUndoStep").click(); eq([L.w, L.roofs[0].slice(0, 4), L.things.length], [30, [4, 4, 9, 9], 2], "Undo puts the size, the plan and the sofa back");
        L.worth = {move_in: 1, land: 1, things: 0}; q("#lmHome").click(); await until(() => q('[data-lm-start="empty"]'), "the start");
        L.sizes = [{kind: "home", width: 30, depth: 30}]; q('[data-lm-start="empty"]').click(); eq(L.worth, null, "no price from the lot before");
        ok(qa("#lmScale option").some(o => /1 tile a metre/.test(o.textContent)), "one tile, not 1 tiles");
      });
    });
    await check("(637) a hairstyle's numbers packed and read back, and which drawing of a style they belong to", async () => {
      const S = StudioScene, a = Float32Array.from({length: 768}, (_, k) => Math.sin(k) / 20), b = a.map((x, k) => k % 7 ? x : -x), size = v => Math.hypot(...v), like = (x, y) => x.reduce((t, v, k) => t + v * y[k], 0) / size(x) / size(y);
      const got = S.hairUnpack(S.hairPack([a, b]));
      ok(got.length === 2 && like([...a], got[0]) > 0.9995 && like([...b], got[1]) > 0.9995 && Math.abs(size(got[0]) - 1) < 1e-6, "as near as makes no difference");
      const ship = await (await fetch("/studio/hair_looks.json")).json(), one = S.hairUnpack(Object.values(ship.looks)[0]);
      eq([one.length, one[0].length], [2, 768], "the ones that come with Studio");
      ok(ship.looks["Adult|f|afhairlong_brown"] || Object.keys(ship.looks).some(k => k.startsWith("Adult|f|")), "a woman's among them");
      S.photoHairNeeds = {model: false, on: true, model_mb: 107}; ok(/Get the model/.test(S.hairModelHtml()), "without the model, how to get it"); S.photoHairNeeds = {model: true, on: true}; eq(S.hairModelHtml(), "", "with it, nothing"); S.photoHairNeeds = null;
    });
    await check("(P1) clothes in the photo's colours: each garment takes the photo's colour where it's worn, a trim stays, and nothing is read where nothing shows", async () => {
      const S = StudioScene, some = (c, n = 40) => Array.from({length: n}, (_, i) => c.map(v => v + i % 3)), near = (h, c) => Math.max(...[1, 3, 5].map((k, i) => Math.abs(parseInt(h.slice(k, k + 2), 16) - c[i]))) < 8;
      const red = [180, 40, 40], blue = [40, 50, 120], brown = [90, 60, 40], white = [240, 240, 240], cloth = {top: [...some(red), ...some(white, 14)], low: some(blue), feet: some(brown, 20)};
      eq(S.clothColours(cloth, "top").map(c => Math.round(c.share * 10)), [7, 3], "a red shirt with some white in it");
      const got = S.tintsFor([{own: "#808080", where: "Top half"}, {own: "#404040", where: "Bottom half"}, {own: "#222222", where: "Feet"}, {own: "#30a030", where: "Top half"}, {own: "#e0e0e0", where: "Bottom half"}, {own: "#30a030", where: "Bottom half"}], 8, cloth);
      ok(near(got[0], red) && near(got[1], blue) && near(got[2], brown), "top, bottom and shoes: " + got);
      ok(near(got[3], white), "the shirt's second colour"); eq(got[4], null, "a pale trim stays as the game has it"); ok(near(got[5], blue), "a strong one with nothing like it in the photo takes the main colour");
      eq(S.tintsFor([{own: "#808080", where: "All over"}], 16, {top: some(red), low: [], feet: []}), [null], "a bottom the photo doesn't show");
      const one = {own: "#808080", label: "body"}, two = S.tintHalves([one], cloth)[0].areas;
      const jeans = S.tintHalves([{own: "#62656b", waist: 0.29, areas: [{lab: [36, 0.4, -3.5], from: 0.35, to: 1, own: "#53555a", where: "Bottom half"}, {lab: [60.3, 0, -3.9], from: 0.04, to: 0.4, own: "#8e9298", where: "Top half"}]}], cloth)[0].areas;
      eq(jeans.map(a => [a.from, a.to, a.lab]), [[0.29, 1, [48.2, 0.2, -3.7]], [0.04, 0.29, [48.2, 0.2, -3.7]]], "jeans with light hips, told from the top by height");
      eq(two.map(a => [a.where, a.from, a.to]), [["Top half", 0, 0.32], ["Bottom half", 0.32, 1]], "an outfit in one cloth, divided at the waist");
      eq(S.tintHalves([one], {top: some([77, 101, 129]), low: some([36, 36, 36]), feet: []})[0].areas.length, 2, "a blue shirt and black trousers");
      eq(S.tintHalves([one], {top: some(red), low: some(red), feet: []}), [one], "a dress stays whole");
      eq(S.shapesOf([["1", "afbodydress_red", "", {top: [200, 0, 0], low: [200, 0, 0]}, 8], ["2", "afbodydress_blue", "", {top: [0, 0, 200], low: [0, 0, 200]}, 8], ["3", "afbodydress_red", "x.package", {top: [0, 0, 200], low: null}, 8]], {top: [10, 10, 190], low: null}, 0).map(([x, all]) => [x[0], all.length]), [["2", 2], ["3", 1]],
        "one of each shape, the colour nearest the photo's, a Downloads one by itself");
    });
    await check("Studio: an MP4's pictures come out of mp4box byte for byte", async () => {
      await StudioScene.kit.veLoad();
      const M = StudioMp4, K = K8();
      const read = async bytes => {   // (its video track, read as Copy movement and the video editor read it)
        const file = await K.mp4File(), buf = bytes.buffer.slice(0), got = [];
        let info = null;
        file.onReady = i => { info = i; }; file.onSamples = (_, __, g) => got.push(...g);
        buf.fileStart = 0; file.appendBuffer(buf); file.flush();
        file.setExtractionOptions(info.videoTracks[0].id, null, {nbSamples: 1e9}); file.start(); file.flush();
        return {got, buf, info, entry: file.getTrackById(info.videoTracks[0].id).mdia.minf.stbl.stsd.entries[0]};
      };
      // the index after the pictures, as phones write it: mp4box 2 lets the pictures go as it reads unless it's asked to keep them
      const sizes = [50, 7, 9, 40, 3], pics = Uint8Array.from({length: 109}, (_, i) => (i * 37 + 5) % 256), avcC = Uint8Array.from([1, 100, 0, 40, 255, 224, 0]);
      const whole = (moov, n = pics) => { const h = M.head(); new DataView(h.buffer).setUint32(h.length - 4, 16 + n.length); return M.cat([h, n, moov]); };
      const a = await read(whole(M.moovFor({W: 64, H: 48, fps: 30, durMs: 167, sizes, keys: [1, 4], video0: 48, avcC, sound: null, mdatAt: 32}).moov));
      eq([a.got.map(x => x.data?.length), a.got.map(x => x.is_sync), a.got.map(x => x.cts)], [sizes, [true, false, false, true, false], [0, 1000, 2000, 3000, 4000]], "each picture's size, key and time");
      eq([...M.cat(a.got.map(x => x.data))], [...pics], "and its bytes");
      eq([...K.boxBytes(a.buf, a.entry.avcC)], [...avcC], "the decoder's settings");
      // an HEVC video's settings hold four bits that are always set, before a number mp4box reads on its own: they go to the decoder as they are in the file
      const hvcC = Uint8Array.from([1, 1, 96, 0, 0, 0, 144, 0, 0, 0, 0, 0, 90, 240, 0, 252, 253, 248, 248, 0, 0, 15, 0]);
      const hvc1 = M.box("hvc1", M.zeros(6), M.u16(1), M.zeros(16), M.u16(64), M.u16(48), M.u32(0x480000), M.u32(0x480000), M.u32(0), M.u16(1), M.zeros(32), M.u16(0x18), M.u16(0xffff), M.box("hvcC", hvcC));
      const trak = M.trak(1, "vide", 167, 1000, 30000, 5000, 64, 48, M.full("stsd", 0, 0, M.u32(1), hvc1), {stts: [[5, 1000]], stss: [1], sizes, offsets: [48, 98, 105, 114, 154]}, null);
      const mvhd = M.full("mvhd", 0, 0, M.u32(0), M.u32(0), M.u32(1000), M.u32(167), M.u32(0x10000), M.u16(0x100), M.zeros(10), M.MATRIX, M.zeros(24), M.u32(2));
      const h = await read(whole(M.box("moov", mvhd, trak)));
      eq([[...K.boxBytes(h.buf, h.entry.hvcC)], h.info.videoTracks[0].codec.slice(0, 4)], [[...hvcC], "hvc1"], "HEVC's settings");
    });
    await check("2358, 2363: a photo Sim not saved is asked about before something else opens, and another person's photo starts another Sim", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const shut = () => q("#scDialog [data-sc-dlg-close]")?.click(), sp = {name: "Ines", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black"};
      try {
        StudioScene.photoDialog({...sp}); await until(() => q("#scPhSteps"), "the photo window");
        const asked = Studio.scene({}); await until(() => q("#scPhLeave"), "the question");
        ok(/Open something else without saving/.test(q("#scPhLeave").textContent), "asked in plain words");
        q("#scPhLeaveKeep").click(); await asked;
        ok(q("#scPhSteps") && !q("#scPhLeave"), "Keep working keeps them");
        const again = Studio.scene({}); await until(() => q("#scPhLeave"), "asked again");
        q("#scPhLeaveGo").click(); await again; ok(!q("#scPhSteps") && sceneOpen(), "Go on: Scene stays open without them");
        StudioScene.photoDialog(); await until(() => q("#scPhIn"), "a new photo Sim");
        const ph = StudioScene.photoOpen; ph.id = "a".repeat(16); ph.spec = {...sp};
        const png = await new Promise(r => Object.assign(document.createElement("canvas"), {width: 80, height: 80}).toBlob(r, "image/png"));
        file8(q("#scPhIn"), "someone else.png", "image/png", await png.arrayBuffer());
        await until(() => q("#ask").open, "changes to the saved one are asked about"); q("#askOk").click();
        await until(() => StudioScene.photoOpen !== ph && StudioScene.photoOpen.src, "a window of their own with the photo");
        eq([StudioScene.photoOpen.id, ph.id], [null, "a".repeat(16)], "saved as someone new; the first one isn't touched");
        ok(qa("#toast > *").some(t => /Ines stays saved/.test(t.textContent)), "and that's said");
        StudioScene.photoOpen.run++; StudioScene.photoOpen.spec = null;
      } finally { shut(); await closeScene(); }
    });

    await check("N1, N4: New Sim starts with no photo, and Wider sliders goes further without moving a face when it's unticked", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const S = StudioScene.state, was = store.get("scWideSliders", false), x = () => q("#scDialog [data-sc-dlg-close]");
      const turn = (el, v) => { el.value = v; el.dispatchEvent(new Event("input", {bubbles: true})); el.dispatchEvent(new Event("change", {bubbles: true})); };
      try {
        store.set("scWideSliders", false);
        StudioScene.forMaker("new"); await until(() => q("#scNwBox") && !q("#scNwBox").inert, "New Sim");
        ok(!q("#scPhIn") && !/photo/i.test(q("#scDialog .sc-dlg-head").innerText + q(".sc-ph2-photos").innerText), "nothing about a photo");
        eq(qa("[data-nw-face]").length, 27, "a plain face and the game's 26");
        x().click(); ok(q("#scDialog").hidden, "closed as it opened: nothing asked");
        StudioScene.forMaker("new"); await until(() => q("#scNwBox") && !q("#scNwBox").inert, "again");
        const ph = StudioScene.photoOpen;
        q('[data-nw-face="Cara"]').click(); eq([ph.spec.fit, q('[data-nw-face="Cara"]').getAttribute("aria-pressed")], [{Cara: 1}, "true"], "a face to start from");
        q("#scNwFace").click(); ok(Object.values(ph.spec.fit).every(v => Math.abs(v) <= 1), "a random one, within the plain sliders");
        q("#scNwBack").click(); eq([ph.spec.fit, q("#scNwBack").hidden], [{Cara: 1}, true], "and back again");
        x().click(); ok(/isn't saved yet/.test(q("#scPhLeave")?.textContent || ""), "changed: asked about"); q("#scPhLeaveKeep").click();
        turn(q("#scNwSex"), "m"); eq([ph.spec.sex, ph.spec.fit], ["m", {Cara: 1}], "the other sex, the same face");
        turn(q("#scNwAge"), "Teen"); eq(ph.age, "Teen", "and another age");
        S.photoReach = {uumodnoselongshort: [-2, 1.5]}; q('[data-ph-grp="nose"]').click();
        const slide = () => q('[data-ph-slider="uumodnoselongshort"]'), ends = () => [slide().min, slide().max, slide().value];
        const wide = on => { q("#scPhWide").checked = on; q("#scPhWide").dispatchEvent(new Event("change", {bubbles: true})); };
        eq([ends(), q("#scPhWide").checked], [["-100", "100", "0"], false], "off to start with");
        wide(true); eq(ends(), ["-200", "150", "0"], "as far as that slider goes, each way");
        turn(slide(), "-170"); eq(ph.spec.fit.uumodnoselongshort, -1.7, "moved there");
        wide(false); eq([ends(), ph.spec.fit.uumodnoselongshort], [["-170", "100", "-170"], -1.7], "unticked: the face stays as it was");
      } finally { store.set("scWideSliders", was); S.photoReach = null; if (!q("#scDialog").hidden) { x()?.click(); q("#scPhLeaveGo")?.click(); } await closeScene(); }
    });
    await check("N2, N3: a copied Sim opens in the same window, with what couldn't be copied said, an outfit for each occasion and its own face", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const S = StudioScene.state, real = window.api, sent = [], x = () => q("#scDialog [data-sc-dlg-close]"), turn = (el, v) => { el.value = v; el.dispatchEvent(new Event("change", {bubbles: true})); };
      const spec = {name: "Arthur Roseland", sex: "m", age: "Elder", fit: {Cara: 1}, tone: 1, eye: "green", brow: "bushy", hair: "black", style: "", outfit: "", v: 2, shape: "a".repeat(16), wears: {formal: ["w:1", ""]}};
      const gone = simsByGuid().values().find(x => Studio.copySim(x) && x.first !== "Arthur");   // (2434: one the game never made a body for)
      const items = {full: [["w:1", "embodytux_black", "", 8, 32]], under: [["w:2", "embodyunderwear_white", "", 8, 64]]};
      window.api = async (u, b) => u === "/api/studio/copysim" ? (sent.push(b), sent.length === 1 ? {error: "they weren't there"} : sent.length === 2 ? {error: "the game never made a body for them", final: true} : {spec: JSON.parse(JSON.stringify(spec)), lost: ["their skin", "their eyes"], own: true, plain: false})
        : String(u).includes("copysim/none.json") ? {none: [gone.guid]} : String(u).includes("face3d/status") ? {state: "ready"} : String(u).includes("/api/studio/wardrobe.json") ? {items: String(u).includes("kind=underwear") ? items.under : String(u).includes("kind=outfit") ? items.full : []} : real(u, b);
      try {
        StudioScene.forMaker("copy"); await until(() => q("#scCopyList [data-sc-copy]"), "who to copy");
        turn(q("#scCopyFind"), "roseland"); q("#scCopyFind").oninput();
        const shown = qa("#scCopyList [data-sc-copy]").filter(b => !b.closest("li").hidden); ok(shown.length && shown.every(b => /roseland/i.test(b.textContent)), "found by name");
        ok(!qa("#scCopyList [data-sc-copy]").some(b => /Toddler|Baby/.test(b.textContent)), "children and older only");
        ok(gone && !q(`#scCopyList [data-sc-copy="${gone.guid}"]`), "nobody without a body");
        shown.find(b => /Arthur/.test(b.textContent)).click();
        ok(/weren't there/.test((await until(() => q("#scCopyAgain"), "said")).closest("#scCopyWait").textContent), "why it couldn't"); q("#scCopyAgain").click();
        ok(/never made a body for them\.$/.test((await until(() => !q("#scCopyAgain") && q("#scCopyWait [role=alert]"), "said")).textContent), "and no Try again where it can't help");
        q("#scCopyOther").click(); (await until(() => q(`#scCopyList [data-sc-copy="${sim("Arthur").guid}"]`), "the list again")).click();
        await until(() => q("#scNwBox") && !q("#scNwBox").inert, "their window");
        const ph = StudioScene.photoOpen; eq([sent[2].guid, ph.spec.name, ph.age, ph.spec.shape], [sim("Arthur").guid, "Arthur Roseland", "Elder", "a".repeat(16)]);
        ok(/Copied from Arthur Roseland\. Arthur stays as they are\..*couldn't be copied: their skin and their eyes/s.test(q(".sc-copysaid").textContent), "what couldn't be copied");
        ok(q("#scPhShapeSay"), "said that the face keeps its own shape");
        q('[data-nw-face="Cban"]').click(); ok(!ph.spec.shape && !q("#scPhShapeSay"), "another face: that shape goes"); q("#scNwBack").click(); eq(ph.spec.shape, "a".repeat(16), "and comes back with the last face");
        q('[data-ph-step="wear"]').click(); eq(qa("#scPhOcc option").map(o => o.textContent), ["Every day", "Formal wear (chosen)", "Pyjamas", "Underwear", "Swimwear", "Athletic wear", "Outerwear"]);
        turn(q("#scPhOcc"), "formal"); await until(() => /^Tux/i.test(q("#scPhOccSay")?.textContent), "its name"); ok(!q("#scPhOutfit"), "only that occasion's");
        turn(q("#scPhOcc"), "underwear"); eq(q("#scPhOccSay").textContent, "The game's choice."); ok(!q("#scPhOccOff"), "nothing to take off");
        q("#scPhWardOpen").click(); (await until(() => q('[data-ward-wear="w:2"]'), "underwear to choose")).click();
        await until(() => ph.spec.wears?.underwear, "chosen"); eq(ph.spec.wears, {formal: ["w:1", ""], underwear: ["w:2", ""]});
        turn(q("#scPhOcc"), "formal"); q("#scPhOccOff").click(); eq(ph.spec.wears, {underwear: ["w:2", ""]}, "the game's choice again");
        turn(q("#scNwSex"), "f"); eq([ph.spec.wears, ph.spec.shape, ph.spec.age], [undefined, "a".repeat(16), "Elder"], "the other sex: clothes start again, the face and age stay");
        q("#scNwCopy").click(); ok(/isn't saved yet/.test((await until(() => q("#scPhLeave"), "asked")).textContent), "asked before another is copied"); q("#scPhLeaveGo").click();
        await until(() => q("#scCopyList [data-sc-copy]"), "the list again");
      } finally { window.api = real; if (!q("#scDialog").hidden) { x()?.click(); q("#scPhLeaveGo")?.click(); } await closeScene(); }
    });
    await check("N2: Copy this Sim on a Sim's page, for children and older", async () => {
      const real = Studio.scene, went = [], a = sim("Arthur");
      try {
        Studio.scene = o => went.push(o);
        openPanel({kind: "sim", guid: a.guid}); (await until(() => q("#dActions [data-sim-copy]"), "Copy this Sim")).click();
        eq(went, [{maker: {copy: {hood: current, guid: a.guid, name: "Arthur Roseland"}}}]);
        eq([Studio.copySim({age: "Toddler"}), Studio.copySim({age: "Child"}), Studio.copySim({age: "Adult", species: "dog"})], [false, true, false]);
      } finally { Studio.scene = real; closePanel(); }
    });
    await check("N1: a saved Sim with no photo opens with the faces to start from, and nothing that needs a photo", async () => {
      const kept = {name: "Nobody", sex: "f", fit: {}, tone: 2, eye: "green", brow: "combed", hair: "black", style: "", outfit: "", v: 2}, ids = [];
      try {
        for (const s of [kept, {...kept, name: "Snapped", codes: {skin: "#aa8866"}}]) ids.push((await api("/api/studio/photosim", {sim: s})).id);
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        for (const [n, bare] of [[0, true], [1, false]]) {
          StudioScene.forMaker({photo: ids[n]}); await until(() => q("#scPhSet [data-ph-grp]"), "their window");
          eq([!!q("#scNwBox"), !!q("#scPhCheck"), !!q("#scPhSims"), !!q("#scNwCopy"), q("[data-ph-step]").textContent.trim()], [bare, !bare, !bare, false, bare ? "1 Start" : "1 Photo"], n ? "made from a photo that wasn't kept" : "made without one");
          q("#scDialog [data-sc-dlg-close]").click();
        }
      } finally { for (const id of ids) await api("/api/studio/photosim/delete", {id}).catch(() => 0); await closeScene(); }
    });
    await check("2391, 2392: a saved scene renamed, an unsaved one opened is kept at once, and the arrows move in Scene's menus", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const S = StudioScene.state, body = name => ({...StudioScene.blank(), hood: current, name, sims: [{guid: sim("Arthur").guid, name: "Arthur", place: {x: 0, y: 0, z: 0, turn: 0}}]});
      const listed = async () => (await api("/api/studio/scenes")).scenes.map(x => x.name); let id = "";
      try {
        id = (await api("/api/studio/scene", {id: "", scene: body("Old name")})).id;
        q("#scOpen").click(); (await until(() => q(`[data-sc-rename="${id}"]`), "Rename")).click();
        await until(() => q("#scSaveGo")?.textContent === "Rename", "its name asked for"); eq(q("#scSaveName").value, "Old name");
        q("#scSaveName").value = "New name"; q("#scSaveGo").click(); await until(() => q(`[data-sc-rename="${id}"]`), "the list again");
        ok((await listed()).includes("New name") && !(await listed()).includes("Old name"), "renamed");
        eq((await api("/api/studio/scene?id=" + id)).scene.sims.length, 1, "and nothing else of it changed");
        await api("/api/studio/autosave", {scene: body("Set aside")}); await api("/api/studio/autosave", {scene: body("Another"), aside: true});
        const x = (await api("/api/studio/unsaved")).scenes.find(y => y.scene.name === "Set aside"); ok(x, "one set aside");
        q("#scDialog [data-sc-dlg-close]").click(); q("#scOpen").click(); (await until(() => q(`[data-sc-aside="${x.at}"]`), "the unsaved one")).click();
        await until(() => S.scene?.name === "Set aside" && S.dirty && S.lastAuto, "opened");
        let left = true; for (let i = 0; i < 50 && left; i++) { await sleep(100); left = (await api("/api/studio/unsaved")).scenes.some(y => y.at === x.at); }
        ok(!left, "and only then forgotten");
        eq([(await api("/api/studio/autosave")).scene.name, S.dirty], ["Set aside", true], "the copy kept is this one");
        const press = k => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true}));
        await until(() => !S.busy && !S.held, "drawn"); q("#scTop .sc-menu [data-sc-menu]").click(); const pop = await until(() => q("#scTop .sc-menu-pop:not([hidden])"), "a menu open"), bs = [...pop.querySelectorAll("button")].filter(b => b.offsetWidth && !b.disabled);
        bs[0].focus(); press("ArrowDown"); ok(document.activeElement === bs[1], "down: " + document.activeElement.textContent);
        press("ArrowUp"); ok(document.activeElement === bs[0], "and up again"); press("End"); ok(pop.contains(document.activeElement) && document.activeElement !== bs[0], "End");
      } finally { if (id) await api("/api/studio/scene/delete", {id}); if (q("#scDialog")?.hidden === false) q("#scDialog [data-sc-dlg-close]")?.click(); await closeScene(); }
    });
