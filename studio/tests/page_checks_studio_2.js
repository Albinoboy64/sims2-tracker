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

    await check("plan 252: a message about something that went wrong goes once something else works", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      try {
        const S = S8();
        S.err = "Couldn't play that move: it isn't in the game. Try again."; K8().sideAndTop();
        ok(/Couldn't play that move/.test(q("#studioScene").textContent), "said to begin with");
        const w = q("#scWeather"); w.selectedIndex = 1; w.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => S.scene.weather, "the weather changed"); await sleep(200);
        eq(S.err, "", "gone after the next thing done");
        ok(!/Couldn't play that move/.test(q("#studioScene").textContent), "and off the screen");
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
        const f = box.querySelector("input"), sel = q("#long8"), told = [], shut = sel.offsetHeight;
        sel.value = "g3"; sel.onchange = () => told.push(sel.value);
        const type = v => { f.value = v; f.dispatchEvent(new Event("input", {bubbles: true})); };
        type("goth person1");
        eq([...sel.options].map(o => o.value), ["g1", "g11", "g13", "g15", "g17", "g19"], "only the Sims with every word");
        ok(sel.size > 1, "shown as a list");
        ok(Math.abs(sel.offsetHeight + parseFloat(getComputedStyle(sel).marginBottom) - shut) < 2, "525: what's below stays where it is");
        key("ArrowDown", f); key("Enter", f);
        eq([told.join(), sel.value, sel.options.length, sel.size, f.value], ["g11", "g11", 61, 0, ""], "the arrows and Enter choose, and the whole list is back");
        sel.options[1].parentElement.label = "Goth household"; type("household"); eq([...sel.options].filter(o => !o.disabled).length, 0, "525: the word household isn't a name");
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

    await check("plan 264: Save and close keeps a photo Sim's changes and closes", async () => {
      const made = await api("/api/studio/photosim", {sim: {name: "Rana", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black"}});
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        StudioScene.photoDialog({...(await api("/api/studio/photosims")).sims.find(v => v.id === made.id), v: 2});
        await until(() => q("#scPhBody") && q("#scPhSave") && q(".sc-phgame"), "the window, its In the game part read (its clicks wait for that first)");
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
