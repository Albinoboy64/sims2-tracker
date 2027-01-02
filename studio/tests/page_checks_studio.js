/* Sims 2 Tracker Studio: checks for its page parts (shell.js, scene.js, s3math.js), run by tests/test_studio_page.py
   in an invisible Edge window with the made-up neighbourhood, Studio switched on. The test's game has no 3D files, so
   Scene's drawing itself isn't checked here (the reference scenes on a scratch tracker do that); everything around it
   is: the side bar, keys, part tabs, entry points, tours, Scene's window, its boxes, Undo and Redo, saved scenes. */
"use strict";
(() => {
  const errors = [], checks = [];
  addEventListener("error", e => errors.push(`${e.message} (line ${e.lineno})`));
  addEventListener("unhandledrejection", e => errors.push("unhandled: " + (e.reason && (e.reason.stack || e.reason))));
  const realError = console.error.bind(console);
  console.error = (...a) => { errors.push("console.error: " + a.map(x => (x && x.stack) || String(x)).join(" ")); realError(...a); };
  window.confirm = () => true;
  // (8.37, item 26) Studio asks in the tracker's own box (window.ask): a check answers it as it answered confirm
  const askText = o => `${o.title} ${(o.html || "").replace(/<[^>]+>/g, "")}`;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  async function until(test, what, ms = 8000) {
    const end = Date.now() + ms;
    for (;;) {
      let v;
      try { v = test(); } catch { v = false; }
      if (v) return v;
      if (Date.now() > end) throw new Error("waited too long for " + what);
      await sleep(40);
    }
  }
  const eq = (got, want, what) => { if (JSON.stringify(got) !== JSON.stringify(want)) throw new Error(`${what}: got ${JSON.stringify(got)}, wanted ${JSON.stringify(want)}`); };
  const ok = (v, what) => { if (!v) throw new Error(what); };
  // (as confirm was answered yes for every check: Studio's leave and close questions are, unless a check answers itself)
  const leaveYes = () => {
    if (!window.ask || window.ask.leaveYes) return;
    const real = window.ask;
    window.ask = Object.assign(o => /^(Leave|Close)/.test(o?.title || "") ? Promise.resolve(true) : real(o), {leaveYes: true});
  };
  async function check(name, fn) {
    leaveYes();
    const before = errors.length, t0 = Date.now();
    let why = "";
    try { await fn(); await sleep(60); } catch (e) { why = String((e && e.message) || e); }
    const extra = errors.splice(before);
    if (extra.length) why = (why ? why + " | " : "") + "script errors: " + extra.join(" | ");
    checks.push(why ? {name, ok: false, why, ms: Date.now() - t0} : {name, ok: true, ms: Date.now() - t0});
  }
  const key = (k, el = document.body, more = {}) => el.dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true, ...more}));
  const sim = first => data.sims.find(s => s.first === first);
  const scripts = () => qa("script[src]").map(s => new URL(s.src).pathname);
  const sceneOpen = () => !!q("#studioScene");
  async function closeScene() {   // (8.37, item 51: Esc never closes a Studio window; its × does)
    for (let i = 0; i < 5 && sceneOpen(); i++) { q("#scClose")?.click(); await sleep(120); }
    if (sceneOpen()) ok(false, "× didn't close Scene: " + JSON.stringify({x: !!q("#scClose"), topLen: q("#scTop")?.innerHTML.length, ve: !!window.StudioVideos?.isOpen}));
  }

  async function run() {
    await check("Studio: the page loads with Studio on", async () => {
      await until(() => qa("#grid .simlink").length, "the table");
      await until(() => q("#tourNext"), "the welcome tour");
      for (let i = 0; i < 20 && q("#tourCard"); i++) { await until(() => q("#tourNext"), "the next step"); q("#tourNext").click(); await sleep(60); }
      ok(!q("#tourCard"), "the welcome tour didn't finish");
      store.set("keysOn", "on"); document.documentElement.dataset.keys = "on";   // (8.37) a new copy starts with them off; these checks use them
      await until(() => panel?.kind === "today", "Today after the welcome tour"); closePanel(true);   // (8.37, item 7) it ends there
      await until(() => window.Studio && q("#sceneBtn"), "the side bar's Scene");
      Studio.here = true;   // (0.45: Scene in this page, not a window of its own, for the checks below)
    });


    await check("Studio: Faces and Babies don't load Scene's code", async () => {   // (0.25: before anything opens Scene)
      const [x, y] = data.sims.filter(s => f3dAble(s)).slice(0, 2);   // (with two Sims, so their 3D paths run)
      Studio.open("faces", {a: x?.guid || "", b: y?.guid || ""}); await sleep(400);
      Studio.open("babies", {a: x?.guid || "", b: y?.guid || ""}); await sleep(400);
      ok(!scripts().includes("/studio/scene.js") && !window.StudioScene && !window.S3, "Scene's code was loaded by Faces or Babies");
      closePanel(true);
    });

    await check("hair from a photo: a photo is read though Scene was never opened (2323)", async () => {   // (before anything opens Scene, as above)
      const realFetch = window.fetch, real = Studio.sceneScripts; let finder = null;
      const info = {kit: {offered: true, here: true, gb: 4, disk_gb: 4.3, getting: {state: "done"}}, job: {state: "idle"}, tested: false};
      ok(!window.StudioScene, "Scene is loaded already, so this shows nothing");
      window.fetch = (u, ...a) => String(u).split("?")[0] === "/api/studio/photohair.json" ? Promise.resolve(new Response(JSON.stringify(info), {headers: {"Content-Type": "application/json"}})) : realFetch(u, ...a);
      Studio.sceneScripts = async () => { await real(); finder ||= StudioScene.findFaces; StudioScene.findFaces = async () => []; };   // (the finder itself has its own checks)
      try {
        q("#makerBtn").click(); (await until(() => q('#studioMaker [data-mk-kind="photohair"]'), "Make for the game")).click();
        await until(() => q("#phFile"), "its page");
        const cv = Object.assign(document.createElement("canvas"), {width: 40, height: 40}); cv.getContext("2d").fillRect(0, 0, 40, 40);
        await StudioPhotoHair.open(new File([await new Promise(r => cv.toBlob(r))], "me.png", {type: "image/png"}));
        ok(/Couldn't find a face/.test(q(".mk-photohair").textContent), "the photo was looked at: " + q(".mk-photohair").textContent.slice(0, 400));
        ok(!sceneOpen(), "Scene itself isn't opened");
      } finally {
        window.fetch = realFetch; Studio.sceneScripts = real; if (finder) StudioScene.findFaces = finder;
        if (window.StudioMaker) StudioMaker.state.dirty = false;
        if (q("#mkClose")) { q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    });

    await check("Studio: Scene opens in a window of its own, or here when none can be opened", async () => {   // (0.45)
      const was = window.open, asked = [];
      const fake = {location: {href: "about:blank", replace: u => { fake.went = u; }}, focus() {}, postMessage(m) { fake.msg = m; }};
      try {
        Studio.here = false;
        window.open = (...a) => { asked.push(a); return fake; };
        await Studio.scene({guids: ["0000a001"]});
        eq(asked[0]?.[1], "s2studio", "the window's name");
        const [at, id1] = fake.went.split("#");
        // (1084) a second one asked for at once: each window address finds its own, once, and no settings are written
        const told = []; const chg = store.changed; store.changed = k => told.push(k);
        try { await Studio.scene({guids: ["0000a002"]}); } finally { store.changed = chg; }
        const id2 = fake.went.split("#")[1];
        ok(at === `${location.origin}/?studio=1` && id1.length > 5 && id1 !== id2, "the address only says which: " + fake.went);
        localStorage.setItem("s2tp.studioAsk.old1", JSON.stringify({ask: {}, at: Date.now() - 61000}));
        localStorage.setItem("s2tp.studioAsk.before1", JSON.stringify({ask: {guids: ["0000a003"]}, at: Date.now() - 5000}));   // (another window's, a while before)
        // (1109) the second address took the first's place before it opened: its window finds both, the first one first
        eq([Studio.askLeft(id2).map(a => a.guids[0]), Studio.askLeft(id2), Studio.askLeft("before1").length, Studio.askLeft("%7B%7D"), told, Object.keys(localStorage).filter(k => k.startsWith("s2tp.studioAsk."))],
          [["0000a001", "0000a002"], [], 1, [], [], []], "what to open is left for it");
        fake.Studio = {inWindow: true}; fake.location.origin = location.origin;   // (already open: told, not reloaded)
        fake.went = "";
        await Studio.scene({scene: "abc"});
        eq(fake.msg?.studioScene?.scene, "abc", "the open window is told what to open");
        eq(fake.went, "", "the open window isn't reloaded");
        ok(!sceneOpen(), "Scene shouldn't open in this page as well");
        window.open = () => null;   // (a window refused: Scene opens here)
        await Studio.scene({});
        await until(() => sceneOpen(), "Scene in this page");
        await closeScene();
      } finally { window.open = was; Studio.here = true; }
    });

    await check("Studio: the 3D maths module passes its own tests", async () => {
      await Studio.scene({});   // (loads s3math.js and scene.js)
      await until(() => sceneOpen(), "Scene");
      eq(S3.check(), [], "S3.check");
      await closeScene();
    });

    await check("Studio: something held is tied to the hand bone by its grip, mirrored for the left hand", async () => {   // (0.46)
      const f = b64 => new Float32Array(Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
      const u = b64 => [...Uint8Array.from(atob(b64), c => c.charCodeAt(0))];
      const stg = {label: "Rose", body: {parts: [{tex: "t", mesh: {n: 2, pos: "", uv: "", tri: ""}}]}, hair: null};
      const r = StudioScene.heldRig(stg, 3, [0.1, 0.2, 0.3, 0, 0, 90], "r"), m = r.body.parts[0].mesh;
      eq(u(m.rig.idx), [3, 0, 0, 0, 3, 0, 0, 0], "every point on the hand bone");
      eq([...f(m.rig.w)], [1, 0, 0, 0, 1, 0, 0, 0], "and only on it");
      const J = [...f(m.rig.joints)].map(v => Math.round(v * 1000) / 1000);
      eq(J.length, 28, "a joint for every bone up to the hand's");
      eq(J.slice(21), [0, 0, 0.707, 0.707, 0.1, 0.2, 0.3], "the grip, as a turn and a place");
      const L = [...f(StudioScene.heldRig(stg, 3, [0.1, 0.2, 0.3, 0, 0, 90], "l").body.parts[0].mesh.rig.joints)].map(v => Math.round(v * 1000) / 1000);
      eq(L.slice(21), [0, 0, -0.707, 0.707, -0.1, 0.2, 0.3], "the left hand's: mirrored across");
      eq(stg.body.parts[0].mesh.rig, undefined, "the piece itself unchanged");
    });

    await check("Studio: the side bar's Studio group has Faces, Scene, Videos, Sim maker and Make for the game", async () => {   // (Part 7; 1.07: Videos; Make for the game, stage 1; Phase 5: Photo Sims, Babies in Family & love)
      ok(!q("#babyBtn").hidden && !q("#facesBtn").hidden, "Faces and Babies in the side bar");
      eq(q("#babyBtn").closest(".rail-group").getAttribute("aria-label"), "Family & love", "Babies with Family & love");
      eq([...q("#studioTools").querySelectorAll(".rail-item:not([hidden])")].map(b => b.querySelector(".lbl").textContent), ["Faces", "Scene", "Videos", "Sim maker", "Make for the game", "Lot maker"], "the Studio group");
      eq(q("#sceneBtn").getAttribute("aria-keyshortcuts"), "D", "Scene's key");
      // (E31) one row: its tools fold under it, and pressing it shows them with its page
      const root = document.documentElement, was = store.get("studioOpen", false);
      if (root.hasAttribute("data-studio-open")) { closePanel(true); q("#studioHomeBtn").click(); }
      ok(!q("#sceneBtn").getClientRects().length && q("#studioHomeBtn").getAttribute("aria-expanded") === "false", "the tools fold away");
      q("#studioHomeBtn").click();
      await until(() => q("#sceneBtn").getClientRects().length && panel?.kind === "studio" && q("#studioHomeBtn").getAttribute("aria-current") === "page", "and show again, with Studio's page");
      q("#studioHomeBtn").click();
      await until(() => !panel && !q("#sceneBtn").getClientRects().length, "a second press puts them away");
      if (was) q("#studioHomeBtn").click();
      closePanel(true);
      ok(!q("#studioBtn") && !q("#studioMore") && !q("#studioMenu"), "no Studio button or menu of parts");
    });

    await check("Studio: 8.37 item 6, the Studio page: each tool with Open, the tour offered until taken, Take the tour in the guide", async () => {
      const was = store.get("studioToured", false);
      try {
        store.set("studioToured", false);
        q("#studioHomeBtn").click();
        await until(() => panel?.kind === "studio" && q("#dBody .studio-home"), "the Studio page");
        eq(q("#dName").textContent, "Studio", "its heading");
        eq(qa("#dBody .studio-home b").map(b => b.textContent), ["Faces", "Scene", "Videos", "Sim maker", "Make for the game", "Lot maker"], "a line for each tool");
        ok(q("#dBody .studio-new [data-studio-tour]"), "the tour is offered");
        ok(TOURS.studio && TOURS.studio.need() && TOURS.studio.steps.length <= 7, "the Studio tour");
        q('#dBody [data-studio-home="facesBtn"]').click();
        await until(() => panel?.kind === "faces", "Open Faces from the Studio page");
        closePanel(true);
        startTour("studio"); await until(() => q("#tourCard"), "the Studio tour");
        endTour(true);
        ok(store.get("studioToured", false), "taken: remembered");
        openPanel({kind: "studio"}); await until(() => q("#dBody .studio-home"), "the Studio page again");
        ok(!q("#dBody .studio-new"), "and no longer offered");
        closePanel(true);
        Studio.guide("lots-bin");
        await until(() => q('#studioGuide[open] [data-studio-tour="lotmaker"]'), "the Lot maker guide's tour");
        q("#studioGuide").close();
        Studio.guide("scene");
        await until(() => q('#studioGuide[open] [data-studio-tour="studio"]'), "the Studio guide's tour");
        q("#studioGuide").close();
        ok(store.get("startStudio", false), "Start here's Try Studio is ticked");
      } finally { store.set("studioToured", was); if (q("#studioGuide")?.open) q("#studioGuide").close(); closePanel(true); }
    });

    await check("Studio: Phase 7, the Studio guide: its pages in Help's Studio group and in its own box, searchable", async () => {
      const ids = Studio.help.map(p => p.id);
      for (const t of ["scene", "scene-pose", "scene-save", "photo", "photo-game", "maker", "maker-game", "lots", "lots-bin", "lots-check", "moves-copy", "moves-mv", "videos", "share", "share-open"])
        ok(ids.includes(t), `no Studio guide page ${t}`);
      openPanel({kind: "help"});
      await until(() => q("#helpQ"), "Help");
      const inHelp = qa("#hgStudio ~ .help-topic, #dBody .help-sec[aria-labelledby=hgStudio] .help-topic").map(t => t.dataset.page);
      ok(["faces", ...ids].every(id => inHelp.includes(id)), "Help's Studio group hasn't every Studio page");
      eq(new Set(qa("#dBody .help-topic").map(t => t.dataset.page)).size, qa("#dBody .help-topic").length, "a Studio page has a tracker page's id");
      ok(qa("#dBody .help-topic h3").every(h => /\?$/.test(h.textContent)), "a Studio page that isn't a question");
      closePanel(true);
      Studio.guide("lots-bin");
      const d = await until(() => q("#studioGuide[open]"), "the Studio guide");
      ok([...d.querySelectorAll('[data-page="lots-bin"] details.more')].every(x => x.open), "the guide didn't open at its page");
      eq(d.querySelectorAll(".help-topic").length, Studio.help.length, "the guide's pages");
      d.querySelector("#sgQ").value = "sims2pack"; d.querySelector("#sgQ").dispatchEvent(new Event("input", {bubbles: true}));
      const shown = [...d.querySelectorAll(".help-topic")].filter(t => !t.hidden);
      ok(shown.length && shown.every(t => /sims2pack/i.test(t.textContent)), "the guide's search");
      d.querySelector("#sgQ").value = "zzqqzz"; d.querySelector("#sgQ").dispatchEvent(new Event("input", {bubbles: true}));
      ok(!d.querySelector(".help-none").hidden, "no 'Nothing in the guide matches'");
      d.querySelector("[data-sg-close]").click();
      ok(!d.open, "Close didn't close the guide");
      await Studio.lots({});
      const g = await until(() => q('#studioLots [data-studio-guide="lots"]'), "the Lot maker's Guide button");
      g.click();
      await until(() => q("#studioGuide[open]"), "the guide from the Lot maker");
      ok(q('#studioGuide [data-page="lots"] details.more')?.open ?? true, "the Lot maker's guide page");
      q("#studioGuide").close(); StudioLots.close();
    });

    await check("Studio: F opens Faces, B opens Babies, D opens Scene", async () => {
      closePanel(true);
      key("f"); await until(() => panel?.kind === "faces", "Faces");
      eq(q("#dName").textContent, "Faces", "the heading");
      key("b"); await until(() => panel?.kind === "baby", "Babies");
      eq(q("#dName").textContent, "Babies", "the heading");
      closePanel(true);
    });

    await check("Studio: Faces has Pose in Scene and Their children, which moves to Babies", async () => {
      const a = sim("Arthur"), b = sim("Beatrice");
      openPanel({kind: "faces", a: a.guid, b: b.guid}); await sleep(150);
      ok(!q("#dActions [data-studio-go]"), "no part tabs on Faces");
      eq(q("#studioToScene")?.textContent, "Pose in Scene", "Pose in Scene");
      ok(q("#facesKids") && q("#facesKids").getAttribute("aria-disabled") !== "true", "Their children, with two Sims");
      ok(!q("#dBody .faces-mode"), "Faces still has its Side by side / Their children switch");
      q("#facesKids").click();
      await until(() => panel?.kind === "baby" && panel.a === a.guid && panel.b === b.guid, "Babies with the same two");
      ok(q("#babyF3d") && !q("#babyTo3d"), "Babies should draw the children itself, not send you to 3D faces");
      openPanel({kind: "faces", a: a.guid, b: b.guid, mode: "kids"}); await sleep(150);   // an old link to Their children
      eq(panel.kind, "baby", "an old Their children link opens Babies");
      closePanel(true);
    });

    await check("Studio: every face on a sheet shares one 3D context, each picture the same as its own view's", async () => {
      // a face with a texture (put straight into the texture cache), drawn the shared way 16 times and its own way once
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const rgba = new Uint8Array(4 * 4 * 4).map((_, i) => i % 4 === 3 ? 255 : (i * 37) % 256);
      F3D_TEX.set("studio-test", Promise.resolve({w: 4, h: 4, rgba}));
      const stage = {face: {pos: b64(new Float32Array([-0.1, 0, 1.5, 0.1, 0, 1.5, 0, 0, 1.75, 0.08, -0.05, 1.7])), uv: b64(new Float32Array([0, 0, 1, 0, 0.5, 1, 1, 1])),
                            tri: b64(new Uint16Array([0, 2, 1, 1, 2, 3]))}, tex: ["studio-test"], hair: null};   // (8.38: facing the camera, as the game's faces do: skin shows from its outside only)
      const box = document.body.appendChild(Object.assign(document.createElement("div"), {style: "position:fixed;left:0;top:0;opacity:0;pointer-events:none"}));
      const canvas = () => box.appendChild(Object.assign(document.createElement("canvas"), {style: "width:132px;height:160px"}));
      const counts = {made: 0, freed: 0};
      const views = [f3dView(canvas(), stage)];
      const gl = Studio.sheets.gl;
      ok(gl, "no shared 3D context");
      const mk = gl.createBuffer, dl = gl.deleteBuffer;
      gl.createBuffer = (...a) => { counts.made++; return mk.apply(gl, a); };
      gl.deleteBuffer = (...a) => { counts.freed++; return dl.apply(gl, a); };
      for (let i = 1; i < 16; i++) views.push(f3dView(canvas(), stage));
      ok(views.every(v => v?.shared), "a plain face sheet's view should be shared");
      eq(Studio.sheets.views.size, 16, "shared views");
      const own = Studio.sheets.realView(canvas(), stage);
      await sleep(300);
      ok(!own.shared && own.gl !== gl, "the comparison view has its own context");
      views[7].draw(0.6); own.draw(0.6);
      const cv = box.querySelectorAll("canvas")[7], w = cv.width, h = cv.height;
      const mine = cv.getContext("2d").getImageData(0, 0, w, h).data, theirs = new Uint8Array(w * h * 4);
      own.gl.readPixels(0, 0, w, h, own.gl.RGBA, own.gl.UNSIGNED_BYTE, theirs);
      let diff = 0, lit = 0;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let k = 0; k < 4; k++) {
        const a = mine[(y * w + x) * 4 + k], b = theirs[((h - 1 - y) * w + x) * 4 + k];
        if (a !== b) diff++;
        if (k === 0 && Math.abs(a - 31) > 3) lit++;
      }
      eq(diff, 0, "values that differ between the shared picture and its own view's");
      ok(lit > 100, "the face wasn't drawn");
      eq(gl.getError(), gl.NO_ERROR, "a 3D error in the shared context");
      // a forced graphics card reset brings the faces back; closing frees what each face put on the card
      const lose = gl.getExtension("WEBGL_lose_context");
      counts.made = counts.freed = 0;   // (from here: what every face makes again after the reset)
      lose.loseContext(); await sleep(100); lose.restoreContext();
      await until(() => !gl.isContextLost(), "the shared context back");
      await sleep(300);
      views[3].draw(1.2);
      eq(gl.getError(), gl.NO_ERROR, "a 3D error after the reset");
      own.close(); views[0].close(); counts.freed = 0;   // (the first face's proxy kept the uncounted createBuffer)
      views.slice(1).forEach(v => v.close());
      eq(Studio.sheets.views.size, 0, "views left after closing");
      ok(!gl.isContextLost(), "closing a face shouldn't take the shared context away");
      ok(counts.made > 0 && counts.freed === counts.made, `buffers made ${counts.made}, freed ${counts.freed}`);
      // a face closed before its texture arrives: nothing is put on the card for it afterwards
      let arrive; F3D_TEX.set("studio-late", new Promise(r => { arrive = r; }));
      const mt = gl.createTexture; let textures = 0;
      gl.createTexture = (...a) => { textures++; return mt.apply(gl, a); };
      const late = f3dView(canvas(), {...stage, tex: ["studio-late"]});
      late.close(); arrive({w: 4, h: 4, rgba}); await sleep(100);
      eq(textures, 0, "textures made for a face after it closed");
      eq(gl.getError(), gl.NO_ERROR, "a 3D error from a face closed early");
      delete gl.createTexture; F3D_TEX.delete("studio-late");
      delete gl.createBuffer; delete gl.deleteBuffer;
      F3D_TEX.delete("studio-test"); box.remove();
    });

    await check("Studio: a Sim's page and a household page offer Pose in Scene", async () => {
      openPanel({kind: "sim", guid: sim("Arthur").guid, tab: "overview"}); await sleep(120);
      eq(q("#dActions [data-studio-scene]")?.textContent, "Pose in Scene", "Pose in Scene on Arthur's page");
      openPanel({kind: "family", id: 1, tab: "members"}); await sleep(120);
      const fam = q("#dActions [data-studio-scene]");
      ok(fam && fam.dataset.studioScene.split(",").length >= 3 && fam.textContent === "Pose in Scene", "Pose in Scene for the Roseland household");
      closePanel(true);
    });

    await check("Studio: Phase 5, P4: Pose in Scene on the family tree, as a family or a legacy's heirs", async () => {
      const realScene = Studio.scene, asked = [], A = sim("Arthur"), B = sim("Beatrice"), C = sim("Clara"), O = sim("Old");
      Studio.scene = async opts => { asked.push(opts); };
      const prefs = data.prefs;
      try {
        openTree(A.guid);
        await until(() => q("#treeview.show #treeScene"), "Pose in Scene on the tree");
        eq([q("#treeScene").textContent, q("#treeScene").classList.contains("primary"), q("#treeScene").nextElementSibling?.id], ["Pose in Scene", true, "treePng"], "the tree's main button, first (279)");
        q("#treeScene").click();
        const shown = [...new Set(qa("#tree [data-node]").map(n => n.dataset.node))];
        ok(shown.includes(O.guid), "Arthur's late father is shown on the tree");
        eq(asked[0]?.layout, "family", "set out as a family");
        eq([...asked[0].guids].sort(), shown.filter(g => g !== O.guid && f3dAble(simsByGuid().get(g))).sort(), "everyone shown who can be posed, not the late father");
        ok([A, B, C].every(s => asked[0].guids.includes(s.guid)), "Arthur, Beatrice and Clara");
        // Legacy family: the founder and heirs in a row, founder first (a founder who died comes as a ghost)
        data.prefs = {...(prefs || {}), legacy_founder: O.guid};
        q("#treeLegacy").click();
        await until(() => q("#dActions [data-legacy-pose]"), "Legacy family's own Pose in Scene");
        q("#dActions [data-legacy-pose]").click();
        eq(asked[1], {guids: [O.guid], layout: "row"}, "the founder (no heirs marked yet), in a row");
      } finally {
        Studio.scene = realScene; data.prefs = prefs;
        closeTree(); closePanel(true);
      }
      // in Scene: the family set out in two rows (tallest at the back); without a layout they arrive side by side
      const S = StudioScene.state, rows = () => new Set(S.scene.sims.map(r => Math.round(r.place.y * 100))).size;
      try {
        await Studio.scene({guids: [A.guid, B.guid, C.guid], layout: "family"});
        await until(() => sceneOpen() && S.scene.sims.length === 3 && rows() === 2, "the family in two rows");
        eq(S.sel, [], "nobody left selected");
      } finally {
        if (sceneOpen()) { await StudioScene.kit.openDoc({...StudioScene.kit.sceneDoc(), sims: [], items: []}); await closeScene(); }   // (the checks after this start from an empty scene)
      }
    });

    await check("Studio: Phase 5, P10: a made video on its Sims' pages, to play, open and remove with Undo", async () => {
      const realFetch = window.fetch, realScene = Studio.scene, asked = [], opened = [], vid = "00000000000000ab";
      let listed = [{id: vid, name: "Hugs <i>and</i> more", at: 5, file: "Hugs.mp4"}];
      const json = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        const p = String(u);
        if (p.startsWith("/api/studio/edit/sim")) { asked.push(p); return json({videos: listed}); }
        if (p === "/api/studio/edit/offpage") { asked.push(p + " " + o.body); return json({was: {id: vid, guid: sim("Arthur").guid, hood: current}}); }
        if (p === "/api/studio/edit/onpage") { asked.push(p + " " + o.body); return json({id: vid}); }
        return realFetch(u, o, ...a);
      };
      Studio.scene = async opts => { opened.push(opts); };
      try {
        dispatchEvent(new Event("focus"));   // (anything asked before is asked again)
        openPanel({kind: "sim", guid: sim("Arthur").guid, tab: "overview"});
        await until(() => q("#studioMade figure"), "the Studio videos on Arthur's page");
        ok(asked[0] === `/api/studio/edit/sim?hood=${encodeURIComponent(current)}&guid=${sim("Arthur").guid}`, "asked for Arthur's: " + asked[0]);
        eq(q("#studioMade h3").textContent, "Studio videos", "its heading");
        eq(q("#studioMade figcaption").textContent, "Hugs <i>and</i> more", "the video's name, as words");
        ok(q("#studioMade video").getAttribute("src") === `/api/studio/edit/file?id=${vid}` && q("#studioMade video").controls, "played on the page");
        q(`[data-studio-openvideo="${vid}"]`).click();
        eq(opened, [{videos: vid}], "Open opens it in the video editor");
        q(`[data-studio-unmade="${vid}"]`).click();
        await until(() => !q("#studioMade"), "taken off the page");
        ok(asked.some(x => x.startsWith("/api/studio/edit/offpage") && JSON.parse(x.split(" ").slice(1).join(" ")).id === vid), "the tracker told");
        const t = [...q("#toast").children].find(x => x.dataset.msg === "Removed from their page" && x.querySelector(".toast-act")?.textContent === "Undo");
        ok(t, "Removed, with Undo");
        t.querySelector(".toast-act").click();
        await until(() => asked.some(x => x.startsWith("/api/studio/edit/onpage")) && q("#studioMade figure"), "Undo puts it back");
        listed = [];
        dispatchEvent(new Event("focus")); renderPanel();
        await until(() => !q("#studioMade"), "no section without videos");
      } finally { window.fetch = realFetch; Studio.scene = realScene; closePanel(true); }
    });

    // (0.35) this window runs with the graphics card turned off (--disable-gpu), so Scene's own drawing gets its
    // software-drawing check here: its shaders build, the background and floor draw, and no 3D error is raised
    await check("Studio: Scene's view draws without a graphics card", async () => {
      await Studio.scene({}); await until(() => sceneOpen() && window.S3View, "Scene's view code");
      await closeScene();
      ok(S3View.able(), "WebGL 2 should work in software drawing");
      const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:80px;height:60px;opacity:0;pointer-events:none"}));
      const view = S3View(cv, [], {size: [80, 60], backdrop: () => [[0, "#c03030"], [1, "#c03030"]], places: [], shadows: () => true});
      try {
        ok(view, "the view didn't start");
        view.draw(0.4, -0.2, 1, 0, [0, 0]);
        const gl = view.gl, px = new Uint8Array(4);
        gl.readPixels(40, 50, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
        ok(px[0] > 150 && px[1] < 90, `the background didn't draw: ${[...px]}`);
        eq(gl.getError(), gl.NO_ERROR, "a 3D error in software drawing");
      } finally { view?.close?.(); cv.remove(); }
    });

    // (8.39) a Sim was a head first, then the rest as each picture arrived
    await check("Studio: Scene draws a Sim only once all of them is here, and says how far it is", async () => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const mesh = z => ({pos: b64(new Float32Array([-1, 0, z, 1, 0, z, 0, 0, z + 1])), nor: b64(new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0])),
        uv: b64(new Float32Array(6)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 1]))});
      const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:80px;height:60px;opacity:0;pointer-events:none"}));
      const real = f3dTex, give = {}, white = {w: 1, h: 1, rgba: new Uint8Array([255, 255, 255, 255])};
      let view, drawn = false, ready = false;
      f3dTex = id => new Promise(r => { give[id] = () => r(white); });
      try {
        view = S3View(cv, [{face: mesh(1), tex: "face", body: {mesh: mesh(0), tex: "body"}}], {size: [80, 60], backdrop: () => [[0, "#000"], [1, "#000"]], places: [], onReady: () => { ready = true; }});
        ok(view && give.face && give.body, "the view asks for both pictures");
        const lit = () => { view.draw(0, 0, 1, 0, [0, 0]); const px = new Uint8Array(80 * 60 * 4); view.gl.readPixels(0, 0, 80, 60, view.gl.RGBA, view.gl.UNSIGNED_BYTE, px); let n = 0; for (let i = 0; i < px.length; i += 4) n += px[i] > 40; return n; };
        const said = []; view.whole(p => said.push(p)).then(() => { drawn = true; });
        give.face(); await sleep(60);
        eq(lit(), 0, "a head on its own was drawn"); eq(said.join(), "50", "half of them is here"); ok(!drawn && !ready, "it said it was done too soon");
        give.body(); await until(() => drawn && ready, "done once both are here");
        ok(lit() > 50, "the whole Sim is drawn");
        view.dropStage(0); eq([lit(), view.gl.getError()], [0, view.gl.NO_ERROR], "(1044) the Sim taken away: the next drawing still goes through");
      } finally { f3dTex = real; view?.close?.(); cv.remove(); }
    });

    await check("9.13: a sunken hot tub with no floor round it shows nothing below the ground, and a leaf held twice only its near side", async () => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer))), real = f3dTex;
      const wall = (y, faces = [0, 1, 2, 0, 2, 3], [lo, hi] = [-1, 1]) => ({pos: b64(new Float32Array([-1, y, lo, 1, y, lo, 1, y, hi, -1, y, hi])), nor: b64(new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0])), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array(faces))});
      const rows = async (stage, turn = 0) => {
        const cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: "position:fixed;left:0;top:0;width:80px;height:80px;opacity:0;pointer-events:none"}));
        let ready = false; const view = S3View(cv, [stage], {size: [80, 80], onReady: () => { ready = true; }, frame: {cx: 0, cz: 0, s: 1.6}, backdrop: () => [[0, "#000"], [1, "#000"]], places: [{x: 0, y: 0, turn: 0}], shadows: () => false});
        try {
          await until(() => ready, "its picture"); view.draw(turn, -0.3, 1, 0, [0, 0]); const px = new Uint8Array(80 * 80 * 4); view.gl.readPixels(0, 0, 80, 80, view.gl.RGBA, view.gl.UNSIGNED_BYTE, px);
          eq(view.gl.getError(), view.gl.NO_ERROR, "no 3D error");
          let n = 0; for (let i = 0; i < px.length; i += 4) n += px[i] > 40; return n;
        } finally { view.close(); cv.remove(); }
      };
      f3dTex = async () => ({w: 1, h: 1, rgba: new Uint8Array([255, 255, 255, 255])});
      try {
        const part = mesh => ({body: {parts: [{mesh, tex: "t"}]}}), both = [0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2];
        const [whole, sunk] = [await rows(part(wall(0.5))), await rows({...part(wall(0.5)), holes: [[0, 0, 0, 0, -1, -1, 1, 0.5]]})];
        ok(whole > 400 && sunk > 0.3 * whole && sunk < 0.7 * whole, `only what's above the ground: ${sunk} of ${whole}`);
        const [twice, once] = [await rows(part({...wall(0, both), cut: 0.5, front: 1})), await rows(part({...wall(0), cut: 0.5, front: 1}))];
        ok(twice > 400, "a leaf held twice is seen: " + twice); ok(once > 400 && await rows(part({...wall(0), cut: 0.5, front: 1}), Math.PI) > 400, "one held once is seen from both sides");
      } finally { f3dTex = real; }
    });

    await check("Studio: Scene opens full window, with its top bar, and Escape steps back, then closes it on a second press", async () => {
      await Studio.scene({});
      await until(() => sceneOpen() && q("#scTop #scListMenu"), "Scene");
      ok(!q("#scTop .sc-parts") && !q("#scShowLeft") && !q("#scHello"), "no part tabs, sheet buttons or first steps (Part 7)");
      // (Phase 5, a11y) the keyboard's focus goes into Scene, and Tab from its last control comes back to its first
      await until(() => q("#studioScene").contains(document.activeElement), "focus inside Scene once it's open");
      const can = [...q("#studioScene").querySelectorAll("button, select, input, [tabindex='0'], summary, a[href]")]
        .filter(x => { if (x.disabled || x.offsetParent === null) return false; x.focus(); return document.activeElement === x; });
      const tabFrom = (el, shift) => { el.focus(); const ev = new KeyboardEvent("keydown", {key: "Tab", shiftKey: shift, bubbles: true, cancelable: true}); el.dispatchEvent(ev); return ev.defaultPrevented; };
      ok(tabFrom(can.at(-1), false) && document.activeElement === can[0], "Tab from Scene's last control goes to its first");
      ok(tabFrom(can[0], true) && document.activeElement === can.at(-1), "Shift+Tab from its first goes to its last");
      // (Phase 7, a11y_check: Tab got out of Scene from a control its list didn't count as last) every Tab stays inside
      const out = can.filter(x => !(tabFrom(x, false) && q("#studioScene").contains(document.activeElement)) || !(tabFrom(x, true) && q("#studioScene").contains(document.activeElement)));
      eq(out.map(x => x.id || x.textContent.trim().slice(0, 30)), [], "Tab and Shift+Tab from each of Scene's controls stay in Scene");
      q("#scCv").focus();
      ok(q("#scListMenuPop") && q("#scRight") && q("#scCv"), "Scene's list and panel");
      ok(q("#scRight").offsetWidth > 0 && q("#scTab-scene"), "the panel is always there, Scene's tab first");
      ok(!q("#scEmpty").hidden && q("#scEmpty [data-sc-add=any]"), "the empty scene says what to do, with Add…");
      q("#scKeys").click(); ok(!q("#scDialog").hidden && /Undo/.test(q("#scDialog").textContent), "the Keys box");
      key("Escape", q("#scDialog button")); ok(q("#scDialog").hidden, "Escape closes the box first");
      key("t", q("#scCv")); await sleep(80);
      ok(!q("#treeview").classList.contains("show"), "a tracker key reached the page behind Scene");
      key("Escape", q("#scCv")); await sleep(150);
      const said = () => qa("#toast .toast.show").some(t => /Press Esc again to close Scene\./.test(t.textContent));
      ok(sceneOpen() && said(), "(8.40) one Escape with nothing selected leaves Scene open and says what a second does");
      key("Escape", q("#scCv"), {repeat: true}); ok(sceneOpen(), "a key held down isn't a second press");
      q("#scCv").dispatchEvent(new PointerEvent("pointerdown", {bubbles: true})); q("#scCv").dispatchEvent(new PointerEvent("pointerup", {bubbles: true}));
      ok(!said(), "a click takes the message back");
      key("Escape", q("#scCv")); ok(sceneOpen() && said(), "and Escape starts again after it");
      key("Escape", q("#scCv")); await sleep(150);
      ok(!sceneOpen() && !said(), "the second closes Scene, and the message goes with it");
    });

    await check("8.37 item 51: Scene's Clear asks first, as nothing cleared can be put back", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const realAsk = window.ask, realApi = window.api, asked = [], cleared = [];
      window.ask = async o => { asked.push(o.title + " " + o.html); return false; };
      window.api = (url, body) => {
        if (url === "/api/studio/clear") { cleared.push(body); return Promise.resolve({usage: {total: 0, parts: []}, gone: 0}); }
        if (url === "/api/studio/info") return Promise.resolve({usage: {total: 3e6, parts: [["removed", "Removed things", 2e6], ["videos", "Downloaded videos", 1e6]]}});
        return realApi(url, body);
      };
      try {
        q("#scKeys").click();
        const about = await until(() => q("#scDialog .sc-about"), "the Keys box's Studio's files");
        about.open = true; about.dispatchEvent(new Event("toggle"));
        const b = await until(() => q('#scDialog [data-sc-clear="removed"]'), "Clear for removed things");
        b.click();
        await until(() => asked.length, "the question");
        await sleep(60);
        ok(/can't be put back/.test(asked[0]), "the question says they go for good: " + asked[0]);
        eq(cleared.length, 0, "No clears nothing");
        window.ask = async () => true;
        b.click();
        await until(() => cleared.length, "the clear after Yes");
        eq(cleared[0].what, "removed", "what was cleared");
      } finally { window.ask = realAsk; window.api = realApi; if (!q("#scDialog").hidden) key("Escape", q("#scDialog button")); }
      await closeScene();
    });
    await check("Studio: Scene's boxes: Add…, a household, open a scene", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      q("#scAddAny").click();
      await until(() => q("#scAddList"), "the Add box");
      ok(qa("#scAddList [data-sc-addsim]").length > 3, "the Sims to add");
      ok(q("#scAddList [data-sc-additem=sofa]") && q("#scAddList [data-sc-additem='+dining']") && q("#scAddPhoto") && q("#scAddFam"), "furniture, a photo Sim and a household in one box");
      const f = q("#scAddFind"); f.value = "zzzz nothing"; f.dispatchEvent(new Event("input", {bubbles: true}));
      ok(!q("#scAddNone").hidden && qa("#scAddList .sc-addgrp").every(g => g.hidden), "Find hides what doesn't match");
      q("#scAddFam").click();
      await until(() => qa("#scDialog [data-sc-fam]").length >= 1, "the household list");
      ok(!/<b>/.test(q("#scDialog").innerHTML.replace(/<b>[^<]*<\/b>/g, "")) && !q("img[src='x']"), "a name ran as HTML");
      { // (8.37, item 28) a household arrives everyone selected, lined up, with Arrange them open
        const fam = qa("#scDialog [data-sc-fam]").find(b => b.dataset.scFam.split(",").length > 1);
        if (fam) {
          const n = fam.dataset.scFam.split(",").length, before = StudioScene.state.scene.sims.length;
          fam.click();
          await until(() => StudioScene.state.scene.sims.length === before + n && StudioScene.state.sel.length === n, "the household in, everyone selected", 20000);
          await until(() => q("#scRight [data-sc-fold=group]"), "Arrange them");
          ok(q("#scRight [data-sc-fold=group]").open, "Arrange them open");
          StudioScene.state.sel = [];
          q("#scAddTop").click(); await until(() => q("#scAddFam"), "the Add box again");
          q("#scAddFam").click(); await until(() => qa("#scDialog [data-sc-fam]").length >= 1, "the household list again");
        }
      }
      key("Escape", q("#scDialog button"));
      q("#scOpen").click(); await until(() => !q("#scDialog").hidden, "the Open box");
      ok(/No saved scenes|Open/.test(q("#scDialog").textContent), "the Open box's contents");
      key("Escape", q("#scDialog button"));
      await closeScene();
    });

    await check("Studio: a Sim who can't be drawn shows why, and nothing breaks", async () => {
      await Studio.scene({guids: [sim("Arthur").guid, sim("Beatrice").guid]});
      await until(() => sceneOpen() && StudioScene.state.scene.sims.length === 2, "two Sims in the scene");
      await until(() => /Couldn.t/.test(q("#scRight").textContent) || !StudioScene.state.busy, "an answer", 15000);
      eq(qa("#scListMenuPop .sc-pick").length, 2, "both listed in In the scene");
      eq(StudioScene.state.sel, ["s0", "s1"], "arrived together: both selected (Part 7)");
      ok(q("#scTab-together")?.getAttribute("aria-selected") === "true", "with Together open");
      eq(qa("#scRight [role=tab]").map(t => t.textContent).slice(0, 4), ["Scene", "Together", "Pose", "Face"], "Scene first, then the pair's tabs (Moves only when one of them can move)");
      { const ids = qa("#studioScene [id]").map(e => e.id); eq(ids.filter((x, i) => ids.indexOf(x) !== i), [], "no id twice in Scene, hidden tabs included"); }
      await closeScene();
    });

    await check("Studio: Phase 5, P14: a scene with Sims this neighbourhood doesn't have says so, and leaves them out on a click", async () => {
      const S = StudioScene.state, msg2 = "2 Sims in this scene aren't in this version of the neighbourhood.", msg1 = "1 Sim in this scene isn't in this version of the neighbourhood.";
      const said = m => [...q("#toast").children].find(t => t.dataset.msg === m);
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && S.scene.sims.length === 1, "Arthur in the scene");
      const doc = JSON.parse(JSON.stringify(StudioScene.kit.sceneDoc()));
      ok(!said(msg1) && !said(msg2), "nothing said while everyone's here");
      const ghost = (guid, name) => ({...doc.sims[0], guid, name, with: "", stance: ""});
      doc.sims.push(ghost("0000fff1", "Gone One"), ghost("0000fff2", "Gone Two"));
      ok(await StudioScene.kit.openDoc(doc), "the scene opened");
      await until(() => said(msg2), "the message");
      eq(S.scene.sims.length, 3, "nobody taken out before the click");
      eq(said(msg2).querySelector(".toast-act").textContent, "Leave them all out", "the choice");
      said(msg2).querySelector(".toast-act").click();
      await until(() => S.scene.sims.length === 1, "the two left out");
      eq([S.scene.sims[0].guid, S.done.length], [sim("Arthur").guid, 1], "Arthur stays; one step");
      key("z", q("#scCv"), {ctrlKey: true});
      await until(() => S.scene.sims.length === 3, "Undo puts them back");
      doc.sims.pop();
      await StudioScene.kit.openDoc(doc);
      await until(() => said(msg1), "one Sim: said for one");
      eq(said(msg1).querySelector(".toast-act").textContent, "Leave them out", "the choice for one");
      said(msg1).querySelector(".toast-x").click(); said(msg2)?.querySelector(".toast-x")?.click();
      await closeScene();
    });

    await check("Studio: Sims arriving together are selected while they're still getting ready", async () => {   // (Part 7, round 2)
      const S = StudioScene.state, was = S.scene, going = Studio.scene({guids: [sim("Arthur").guid, sim("Beatrice").guid]});
      await until(() => sceneOpen() && S.scene !== was && S.scene?.sims.length === 2, "two Sims in a new scene");
      eq(S.sel, ["s0", "s1"], "both selected as soon as they're in the scene");
      await going;
      eq(S.sel, ["s0", "s1"], "still selected once they've loaded");
      await closeScene();
    });

    await check("Studio: a pose's first moment tells standing, a seat and the floor apart", async () => {   // (Part 7, round 2)
      // a made-up skeleton: hips at h, each leg a thigh and a shin of 0.45 m, shin and foot along the given offsets
      const body = (h, knee, foot) => S3.skeleton([["root_trans", -1, -1, 0, 0, 0, 1, 0, 0, h], ["pelvis", 0, -1, 0, 0, 0, 1, 0, 0, 0],
        ...["l", "r"].flatMap((sd, k) => { const at = 2 + k * 3; return [[sd + "_thigh", 1, -1, 0, 0, 0, 1, k ? -0.1 : 0.1, 0, 0], [sd + "_calf", at, -1, 0, 0, 0, 1, ...knee], [sd + "_foot", at + 1, -1, 0, 0, 0, 1, ...foot]]; })]);
      const stand = body(0.95, [0, 0, -0.45], [0, 0, -0.45]), chair = body(0.5, [0, 0.45, 0], [0, 0, -0.45]);
      const floor = body(0.15, [0, 0.45, 0], [0, 0.45, 0]), squat = body(0.5, [0, 0.3, -0.33], [0, -0.3, -0.33]);
      eq([stand, chair, floor, squat].map(StudioScene.poseRest), ["stand", "seat", "floor", "stand"], "standing, on a seat, on the floor, a squat");
      // the balance hint: never for a baby, or for a pose sitting or lying on the floor
      const lean = body(0.95, [0, 0, -0.45], [0, 0, -0.45]); lean.t[0] = [0, 0.6, 0.95]; lean.t[2] = [0.1, -0.6, 0]; lean.t[5] = [-0.1, -0.6, 0];
      const who = (sk, age) => ({sk, rec: {stance: "", seat: null}, sim: {age}});
      ok(StudioScene.balanceHint(who(lean, "Adult")), "a standing Sim leaning past their feet is warned");
      eq([StudioScene.balanceHint(who(lean, "Baby")), StudioScene.balanceHint(who(floor, "Adult"))], ["", ""], "no warning for a baby or on the floor");
    });

    await check("Studio: Sims who have died can be added, as ghosts", async () => {
      const S = StudioScene.state, old = sim("Old");
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      q("#scAddAny").click();
      await until(() => q("#scAddList"), "the Add box");
      const grp = qa("#scAddList .sc-addgrp").find(g => /died/.test(g.querySelector("h4").textContent));
      ok(grp && grp.querySelector(`[data-sc-addsim="${old.guid}"]`), "Old Roseland under Sims who have died");
      key("Escape", q("#scAddFind"));
      await Studio.scene({guids: [old.guid]});
      await until(() => S.scene.sims.length === 1, "him in the scene");
      eq([S.scene.sims[0].guid, S.scene.sims[0].ghost], [old.guid, "oldage"], "a ghost, old age to start with");
      await closeScene();
    });

    await check("Studio: pets can be added to Scene", async () => {
      const S = StudioScene.state, dog = [...(data.pets || []), ...data.sims].find(x => x.first === "Porthos");
      ok(dog, "Porthos in the test data");
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      q("#scAddAny").click();
      await until(() => q("#scAddList"), "the Add box");
      const grp = qa("#scAddList .sc-addgrp").find(g => g.querySelector("h4").textContent === "Pets");
      ok(grp && grp.querySelector(`[data-sc-addsim="${dog.guid}"]`), "Porthos under Pets");
      ok(!/later version/.test(q("#scDialog").textContent), "still says pets come later");
      key("Escape", q("#scAddFind"));
      await Studio.scene({guids: [dog.guid]});
      await until(() => S.scene.sims.length === 1 && S.scene.sims[0].guid === dog.guid, "Porthos in the scene");
      await closeScene();
    });

    await check("Studio: Timeline shows the timeline; its length goes through Undo", async () => {
      const S = StudioScene.state;
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      ok(q("#scTime").hidden, "the timeline shows before Timeline is pressed");
      eq(q("#scAnim b").textContent, "Timeline", "named Timeline (Part 7)");
      q("#scAnim").click();
      await until(() => !q("#scTime").hidden && q("#scTPlay") && q("#scTimeAt"), "the timeline");
      eq(q("#scAnim").getAttribute("aria-pressed"), "true", "Timeline pressed");
      const was = S.scene.timeline?.len ?? 4, steps = S.done.length;
      q("#scTLen").value = "10"; q("#scTLen").dispatchEvent(new Event("change", {bubbles: true}));
      await until(() => S.scene.timeline.len === 10 && S.done.length === steps + 1, "a 10 second timeline, one step");
      eq(q("#scTimeAt").max, "10", "the slider's end");
      key("z", q("#scCv"), {ctrlKey: true}); await sleep(100);
      eq(S.scene.timeline.len, was, "Undo puts the length back");
      ok(!q("#scTRec") && q("#scTAlive") && q("#scTLoop"), "Alive and Loop; recording is Save picture or video's alone (E39)");
      q("#scAnim").click(); await sleep(50);
      ok(q("#scTime").hidden, "Timeline again hides it");
      await closeScene();
    });

    await check("Studio: a Sim's sound: the game's or your own, chosen in the picker and undone", async () => {
      const S = StudioScene.state;
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && S.scene.sims.length === 1, "Arthur in the scene");
      await StudioScene.soundDialog(0);
      await until(() => q("#scSndBody") && (q("#scSndSet") || q("#scVoSpk") || /didn.t find/.test(q("#scSndBody").textContent) || q("[data-snd-tab=own].on")), "the sound picker", 20000);
      // (0.84) a Sim's picker opens on their own voice (the test's stand-in list of two lines), by mood
      if (q("[data-snd-tab=voice].on")) {
        await until(() => q("#scVoSpk"), "Their voice");
        const uses = () => q("#scVoLines")?.querySelectorAll("[data-vo-use]").length;
        eq([q("#scVoSpk").value, q("#scVoMood").value, uses()], ["ama", "talk", 1], "Arthur's own voice, chatting first");
        q("#scVoMood").value = "any"; q("#scVoMood").dispatchEvent(new Event("change"));
        await until(() => uses() === 2, "every line in any mood");
      }
      eq(StudioScene.speakerOf({sim: {age: "Adult", gender: "Female", voice: 28573}}, {}), "af" + (28573 & 1 ? "b" : "a"), "an adult's voice from their Voice Type");
      eq([["Teen", "Male"], ["Elder", "Female"], ["Child", "Male"], ["Young Adult", "Male"]].map(([age, gender]) => StudioScene.speakerOf({sim: {age, gender}}, {})), ["tma", "efa", "ca", "tma"], "other ages' voices (students: the teen voice)");
      eq([StudioScene.speakerOf({sim: {species: "Large dog"}}, {}), StudioScene.speakerOf({sim: {species: "Small dog"}}, {})], ["nda", "nla"], "dogs' voices");
      eq(StudioScene.speakerOf({sim: {age: "Adult", gender: "Male", voice: 3, dead: true}}, {ghost: "oldage"}), "amg", "a ghost's voice");
      q("[data-snd-tab=own]").click();
      await until(() => /None yet|Use/.test(q("#scSndBody").textContent), "your own sounds");
      ok(q("#scSndFile") && q("#scSndMic"), "Add a sound file and Record with the microphone");
      const n = 800, b = new ArrayBuffer(44 + n * 2), d = new DataView(b), w = (o, t) => [...t].forEach((c, k) => d.setUint8(o + k, c.charCodeAt(0)));
      w(0, "RIFF"); d.setUint32(4, 36 + n * 2, true); w(8, "WAVE"); w(12, "fmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
      d.setUint32(24, 8000, true); d.setUint32(28, 16000, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); w(36, "data"); d.setUint32(40, n * 2, true);
      const id = (await api("/api/studio/mysound", {data: btoa(String.fromCharCode(...new Uint8Array(b))), name: "Page check tone"})).id;
      StudioScene.sound.own = null;
      q("[data-snd-tab=game]").click(); await sleep(50); q("[data-snd-tab=own]").click();
      await until(() => q(`[data-snd-use="own:${id}"]`), "the new sound listed");
      const steps = S.done.length;
      q(`[data-snd-use="own:${id}"]`).click();
      await until(() => S.scene.sims[0].sound?.src === "own:" + id, "Arthur's sound");
      eq([S.scene.sims[0].sound.name, S.done.length], ["Page check tone", steps + 1], "named, one step");
      ok(q("#scDialog").hidden, "the picker closes");
      key("z", q("#scCv"), {ctrlKey: true});
      await until(() => !S.scene.sims[0].sound, "Undo to take the sound off", 5000);
      await closeScene();
    });

    await check("Studio: Phase 5, P9: songs on the game's radio first in Scene's music, and a music video's song onto the radio", async () => {
      const S = StudioScene.state, realFetch = window.fetch, sid = "0123456789abcdef", asked = [];
      const tone = (secs, rate) => { const n = Math.round(secs * rate), b = new ArrayBuffer(44 + n * 2), d = new DataView(b), w = (o, t) => [...t].forEach((c, k) => d.setUint8(o + k, c.charCodeAt(0)));
        w(0, "RIFF"); d.setUint32(4, 36 + n * 2, true); w(8, "WAVE"); w(12, "fmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
        d.setUint32(24, rate, true); d.setUint32(28, rate * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); w(36, "data"); d.setUint32(40, n * 2, true);
        for (let i = 0; i < n; i++) d.setInt16(44 + i * 2, Math.round(8000 * Math.sin(i / 8)), true); return b; };
      window.fetch = (u, ...a) => {
        const p = String(u);
        if (p.startsWith("/api/studio/gamesongs")) { asked.push(p); return Promise.resolve(new Response(JSON.stringify({stations: [{key: "pop", name: "Pop"}], songs: [{file: "Sims 2 Tracker Tune.mp3", station: "pop", station_name: "Pop", state: "saved", id: sid}]}), {headers: {"Content-Type": "application/json"}})); }
        if (p.startsWith("/api/studio/radiosong")) { asked.push(p); return Promise.resolve(new Response(tone(1, 8000), {headers: {"Content-Type": "audio/wav"}})); }
        return realFetch(u, ...a);
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        await StudioScene.soundDialog("music");
        await until(() => q(`#scRadio [data-snd-use="radio:${sid}"]`), "the radio's songs in the music picker");
        ok(q("#scRadio").compareDocumentPosition(q("#scDialog .sc-seg")) & Node.DOCUMENT_POSITION_FOLLOWING, "listed first, above the game's and your own");
        ok(/On the game's radio/.test(q("#scRadio").textContent) && /Tune/.test(q("#scRadio").textContent) && /Pop/.test(q("#scRadio").textContent), "named, with its station");
        const steps = S.done.length;
        q(`#scRadio [data-snd-use="radio:${sid}"]`).click();
        await until(() => S.scene.music?.src === "radio:" + sid, "the song as the scene's music");
        eq([S.scene.music.name, S.done.length], ["Tune", steps + 1], "named, one step");
        eq(StudioScene.kit.soundUrl("radio:" + sid), "/api/studio/radiosong?id=" + sid, "played from the station's folder");
        key("z", q("#scCv"), {ctrlKey: true});
        await until(() => !S.scene.music, "Undo takes it off");
        // a finished music video's song: made into a WAV the game plays, then Put a song in the game with it chosen
        if (!window.StudioMusicVideo) await StudioScene.musicVideo();
        await until(() => window.StudioMusicVideo, "the music video maker's code");
        const ctx = new OfflineAudioContext(2, 44100, 44100), buf = ctx.createBuffer(2, 4410, 44100);
        buf.getChannelData(0).fill(0.5); buf.getChannelData(1).fill(-1);
        const wav = new DataView(StudioMusicVideo.wavOf(buf));
        eq([wav.getUint32(4, true) + 8, wav.getUint16(22, true), wav.getUint32(24, true), wav.getUint16(34, true), wav.getUint32(40, true)], [44 + 4410 * 4, 2, 44100, 16, 4410 * 4], "16-bit stereo at 44.1 kHz, sized right");
        eq([wav.getInt16(44, true), wav.getInt16(46, true)], [16383, -32768], "the samples");
        const mst = StudioMusicVideo.state, was = [mst.blob, mst.p];
        mst.blob = new Blob([tone(1.5, 22050)], {type: "audio/wav"}); mst.p = {...(mst.p || {}), name: "My <dance> song!"};
        const btn = document.createElement("button");
        try { await StudioMusicVideo.toRadio(btn); } finally { [mst.blob, mst.p] = was; }
        await until(() => q("#scSongBody #scSongGo"), "Put a song in the game");
        ok(/My dance song\.wav/.test(q("#scSongBody").textContent) && !q("#scSongGo").disabled, "the music video's song chosen, ready to put on a station");
        ok(!btn.disabled, "the button is back");
        {   // (8.35) an error or a stop in the music video maker says what's next with a button, not one line
          const host = document.createElement("div"), wasBox = mst.box;
          host.innerHTML = `<div id="mvBody"></div>`; document.body.append(host); mst.box = host;
          let ran = 0;
          try {
            StudioMusicVideo.stuck("Couldn't copy the movement: the video wouldn't open. Try again.", () => ran++, {cast: true});
            eq([host.querySelector(".err")?.textContent, host.querySelector("#mvRetry")?.textContent, host.querySelector("#mvToCast")?.textContent],
               ["Couldn't copy the movement: the video wouldn't open. Try again.", "Try again", "Back to the cast"], "an error, Try again and Back to the cast");
            host.querySelector("#mvRetry").click();
            eq(ran, 1, "Try again runs the step again");
            StudioMusicVideo.stuck("Stopped. What's been copied is kept.", () => ran++, {stopped: true});
            eq([host.querySelector(".hint")?.textContent, host.querySelector("#mvRetry")?.textContent, !!host.querySelector("#mvToCast")], ["Stopped. What's been copied is kept.", "Carry on", false], "a stop: Carry on");
          } finally { mst.box = wasBox; host.remove(); }
        }
        q("#scDialog [data-sc-dlg-close]").click();
        await closeScene();
        ok(asked.some(p => p.startsWith("/api/studio/gamesongs")), "the radio's songs were asked for");
      } finally { window.fetch = realFetch; }
    });

    await check("Studio: Make it loop: the end meets the start, and people copied together keep together (652)", async () => {
      const ax = (x, y, z, d) => { const h = d * Math.PI / 360, s = Math.sin(h); return [x * s, y * s, z * s, Math.cos(h)].map(v => Math.round(v * 1e4)); };
      const bones = ["pelvis", "head", "l_upperarm"], n = 121, fps = 15, F = [...Array(n).keys()], wave = (f, per, k) => k * Math.sin(2 * Math.PI * f / per);
      // (a beat every 36 frames, drifting across and turning as it goes, the arm on a beat twice as long: 72 frames, 4.8 s, is the one that fits)
      const m = {at: 1, fps, bones, name: "made up", q: F.flatMap(f => [...ax(0, 0, 1, wave(f, 36, 12)), ...ax(0, 0, 1, wave(f, 36, 30)), ...ax(0, 1, 0, 30 + wave(f + 18, 72, 50))]),
                 lift: F.map(f => Math.round(wave(f, 36, 60))), turn: F.map(f => 3 * f), x: F.map(f => 2 * f), y: F.map(() => 0), cuts: [2], face: {names: ["open"], v: F.map(f => f)}};
      const got = StudioScene.loopFind([m], false), l = StudioScene.loopMade(m, got.s, got.L), B = bones.length, L = got.L;
      eq([L, got.len, l.at, l.lift.length, l.q.length], [72, 4.8, 0, 73, 73 * 12], "the length its own beat comes round in, from the timeline's start");
      eq([l.q.slice(L * 12), l.lift[L], l.turn[L], l.x[L], l.face.v[L]], [l.q.slice(0, 12), l.lift[0], l.turn[0], l.x[0], l.face.v[0]], "the last frame is the first: the pose, the height, the way they face, where they stand and the face");
      ok(Math.max(...F.slice(1, L + 1).map(f => Math.abs(l.x[f] - l.x[f - 1]))) <= 3, "the way back is spread out, with no jump");
      eq(StudioScene.loopFind([m], true).s, 0, "with a song playing, the start stays where it was");
      eq(StudioScene.loopFind([{...m, lift: m.lift.slice(0, 20)}], false), null, "too short to loop");
      const spin = StudioScene.loopMade({...m, turn: F.map(f => Math.round(2000 * Math.PI * f / 72))}, 0, 72);
      ok(Math.abs(spin.turn[72] - spin.turn[0] - 2000 * Math.PI) < 2, "a whole turn round is kept");
      const odd = StudioScene.loopFind([m, {...m, q: F.flatMap(f => [...ax(0, 0, 1, 0), ...ax(0, 0, 1, wave(f, 45, 60)), ...ax(0, 1, 0, 0)])}], false);
      ok(odd.gap > got.gap, "two people are judged together");
    });
    await check("Studio: Smooth and fix: under the floor, a turn-around, a spike and a still stretch", async () => {
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && StudioScene.state.scene.sims.length === 1, "Arthur in the scene");
      // (a small body of our own, as the page checks have no game models: hips 1 m up, legs, toes 1.6 cm up, back, head, arms)
      const bones = [["pelvis", -1, [0, 0, 1]], ["l_thigh", 0, [-0.08, 0, -0.05]], ["l_calf", 1, [0, 0, -0.45]], ["l_foot", 2, [0, 0, -0.43]], ["l_toe", 3, [0, 0.12, -0.054]],
                     ["r_thigh", 0, [0.08, 0, -0.05]], ["r_calf", 5, [0, 0, -0.45]], ["r_foot", 6, [0, 0, -0.43]], ["r_toe", 7, [0, 0.12, -0.054]],
                     ["spine1", 0, [0, 0, 0.15]], ["spine2", 9, [0, 0, 0.15]], ["head", 10, [0, 0, 0.3]],
                     ["l_upperarm", 10, [-0.18, 0, 0.1]], ["l_forearm", 12, [0, 0, -0.28]], ["l_hand", 13, [0, 0, -0.26]],
                     ["r_upperarm", 10, [0.18, 0, 0.1]], ["r_forearm", 15, [0, 0, -0.28]], ["r_hand", 16, [0, 0, -0.26]]];
      const sk = {names: bones.map(b => b[0]), at: Object.fromEntries(bones.map((b, i) => [b[0], i])), parent: bones.map(b => b[1]), t: bones.map(b => b[2]), q: bones.map(() => [0, 0, 0, 1])};
      const a = {sk, start0: sk}, base = sk, names = sk.names;
      const n = 40, B = names.length, q = [];
      let seed = 3; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5;
      for (let f = 0; f < n; f++) names.forEach(nm => { const r = base.q[base.at[nm]], w = [r[0] + 0.004 * rnd(), r[1] + 0.004 * rnd(), r[2] + 0.004 * rnd(), r[3]], l = Math.hypot(...w); q.push(...w.map(c => Math.round(c / l * 1e4))); });
      const m0 = {fps: 15, bones: names, q, at: 0, name: "Page check",
                  lift: Array.from({length: n}, (_, f) => f === 20 ? 300 : -30),   // (3 cm under the floor, a spike up at 20)
                  turn: Array.from({length: n}, (_, f) => f >= 10 && f < 13 ? 3142 : 0),   // (the hips seemed to swap sides for three frames)
                  x: Array(n).fill(0), y: Array(n).fill(0)};
      const was = JSON.stringify(m0), before = StudioScene.fixMetrics(a, m0);
      ok(before.under > 30 && before.flips === 2, "under the floor and two turns-around before (" + JSON.stringify(before) + ")");
      const m = StudioScene.smoothFix(a, m0, {flips: true, smooth: "normal", still: true, floor: true, feet: true, limits: true, stay: false}), after = StudioScene.fixMetrics(a, m);
      eq([after.under, after.flips], [0, 0], "never under the floor, no turns-around (" + JSON.stringify(after) + ")");
      // (1588) a half turn that doesn't come back is a real one: no one's turned round for the rest; the nearest two are a pair, inside a shot
      const steps = (...at) => Array.from({length: n}, (_, f) => 3142 * (at.filter(x => f >= x).length % 2)), way = xs => [0, 12, 17, 26, 39].map(f => Math.round(xs[f] / 3141.59)).map(v => Math.abs(v % 2)), most = xs => Math.max(...xs.slice(1).map((v, f) => Math.abs(v - xs[f])));
      const one = StudioScene.undoFlips(steps(20)), full = StudioScene.smoothFix(a, {...m0, turn: steps(20)}, {flips: true, smooth: "normal", still: true, floor: true, feet: true, limits: true, stay: false});
      eq([way(one), way(full.turn), StudioScene.fixMetrics(a, {...m0, turn: one}).flips], [[0, 0, 0, 1, 1], [0, 0, 0, 1, 1], 0], "one way: they still face as they ended");
      ok(most(one) < 700, "and it's eased: " + most(one));
      for (const at of [1, 2, 3, 37, 38, 39]) { const was = steps(at), now = StudioScene.undoFlips(was); eq([now[0], now.at(-1)], [was[0], was.at(-1)], "(1814) a clip's ends stay as they were, turned at " + at); }
      { const was = steps(12), now = StudioScene.undoFlips(was, [10, 15]); eq([9, 10, 14, 15].map(f => now[f]), [9, 10, 14, 15].map(f => was[f]), "and a shot's"); }
      eq([way(StudioScene.undoFlips(steps(10, 14))), way(StudioScene.undoFlips(steps(5, 15, 18)))], [[0, 0, 0, 0, 0], [0, 1, 1, 1, 1]], "there and back is undone; of three, the nearest two");
      eq([way(StudioScene.undoFlips(steps(14, 26))), way(StudioScene.undoFlips(steps(14, 26), [20])), way(StudioScene.undoFlips(steps(5, 30))), StudioScene.undoFlips(steps(20), [20])], [[0, 0, 0, 0, 0], [0, 0, 1, 0, 0], [0, 1, 1, 1, 0], steps(20)],
         "not across a cut, nor over a second apart, and a cut itself is left");
      ok(after.jitter < before.jitter / 2, "steadier (" + before.jitter.toFixed(1) + " to " + after.jitter.toFixed(1) + " mm)");
      ok(Math.max(...m.lift) - Math.min(...m.lift) < 15, "the spike gone and the body held on the floor (" + Math.min(...m.lift) + " to " + Math.max(...m.lift) + ")");
      ok(Math.max(...m.x.map(Math.abs), ...m.y.map(Math.abs)) < 20, "standing still, it doesn't wander");
      ok(m.q.length === m0.q.length && m.q.every(Number.isInteger) && JSON.stringify(m0) === was, "whole numbers, the same size, and the movement it was given left as it was");
      ok(StudioScene.fixAdvice(a, {motion: m0}).includes("Smooth and fix"), "Smooth and fix suggested for the shaky copy");
      eq(StudioScene.fixAdvice(a, {motion: m}), "", "and not once it's fixed");
      const st = StudioScene.smoothFix(a, m0, {stay: true});
      ok(!st.x && !st.y, "Stay on the spot takes the travel out");
      const dip = {...m0, lift: Array.from({length: n}, (_, f) => f === 15 || f === 16 ? -50 : 0), turn: Array(n).fill(0)};   // (5 cm through the floor for two frames)
      eq(StudioScene.fixMetrics(a, StudioScene.smoothFix(a, dip, {floor: true, smooth: "normal"})).under, 0, "a short dip through the floor lifted out too");
      // (801) each tick by itself: none changes nothing, and the floor alone leaves the legs as copied
      const off = {smooth: "", still: false, flips: false, floor: false, feet: false, limits: false, stay: false}, flat = {...dip, lift: Array(n).fill(-30)};
      const none = StudioScene.smoothFix(a, flat, off), low = StudioScene.smoothFix(a, flat, {...off, floor: true});
      eq([JSON.stringify(none.q) === JSON.stringify(flat.q), JSON.stringify(none.lift) === JSON.stringify(flat.lift)], [true, true], "no ticks, the copy as it was");
      eq([StudioScene.fixMetrics(a, low).under, JSON.stringify(low.q) === JSON.stringify(flat.q)], [0, true], "Never through the floor moves them up, and nothing else");
      // (8.64) the smoothing works shot by shot: what changes at a cut changes there, not over the frames either side
      const shot = f => +(f >= 20), cutM = {...m0, cuts: [20], lift: m0.lift.map((_, f) => 200 * shot(f)), turn: Array(n).fill(0), x: m0.x.map((_, f) => 500 * shot(f)),
        q: m0.q.map((_, k) => { const f = Math.floor(k / (4 * B)), head = Math.floor(k / 4) % B === names.indexOf("head"); return [0, head ? Math.round(5000 * shot(f)) : 0, 0, head && shot(f) ? 8660 : 10000][k % 4]; })};
      const cs = StudioScene.smoothFix(a, cutM, {smooth: "normal"}), hq = f => cs.q[(f * B + names.indexOf("head")) * 4 + 1];
      eq([cs.lift[19], cs.lift[20], cs.x[19], cs.x[20], hq(19), hq(20)], [0, 200, 0, 500, 0, 5000], "smoothing doesn't run across a cut");
      // (633) a head flicked 60 degrees aside and back in under half a second keeps its speed; the same turn of the back is still smoothed, and so is a head's shaking
      const turnOf = (bone, deg) => ({...m0, lift: Array(n).fill(0), turn: Array(n).fill(0), q: m0.q.map((_, k) => { const f = Math.floor(k / (4 * B)), h = Math.floor(k / 4) % B === names.indexOf(bone) ? deg(f) * Math.PI / 360 : 0; return [0, 0, Math.round(1e4 * Math.sin(h)), Math.round(1e4 * Math.cos(h))][k % 4]; })});
      const fastest = (bone, deg) => { const s = StudioScene.smoothFix(a, turnOf(bone, deg), {smooth: "normal"}), z = f => 2 * Math.asin(s.q[(f * B + names.indexOf(bone)) * 4 + 2] / 1e4) * 180 / Math.PI; return Math.max(...Array.from({length: n - 1}, (_, f) => Math.abs(z(f + 1) - z(f)))); };
      const snap = f => 60 * Math.max(0, 1 - Math.abs(f - 20) / 3), shake = f => f % 2 ? 1.5 : -1.5;
      const [headSnap, backSnap, headShake] = [fastest("head", snap), fastest("spine1", snap), fastest("head", shake)];
      // (1080) a head that wobbles 10 degrees goes as fast as a turn, but isn't one: smoothed as much as the back is
      const wobble = f => 7 * Math.sin(f * 2 * Math.PI / 8), [headWob, backWob] = [fastest("head", wobble), fastest("spine1", wobble)];
      ok(Math.abs(headWob - backWob) < 0.1 && headWob < 5, `a wobbling head is smoothed (${headWob.toFixed(2)}, the back ${backWob.toFixed(2)} degrees a frame)`);
      ok(headSnap > 19 && backSnap < 17.5 && headShake < 1, `a fast head turn kept, shaking smoothed (${[headSnap, backSnap, headShake].map(v => v.toFixed(1)).join(", ")} degrees a frame, of 20, 20 and 3)`);
      // (632) a foot that only slides in as it lands isn't a planted foot sliding
      const landing = {...m0, lift: Array(n).fill(0), turn: Array(n).fill(0), q: turnOf("head", () => 0).q, x: Array.from({length: n}, (_, f) => f === 1 ? 20 : f === 0 ? 0 : 20)}, creeping = {...landing, x: landing.x.map((_, f) => 10 * f)};
      const [sLand, sCreep] = [StudioScene.fixMetrics(a, landing), StudioScene.fixMetrics(a, creeping)];
      ok(sLand.slide < 0.1 && sLand.planted > 50 && Math.abs(sCreep.slide - 15) < 1, `sliding counts a foot that's down, not one landing (${sLand.slide.toFixed(1)}, ${sCreep.slide.toFixed(1)} cm a second)`);
      // (1080) a quick step of two or three frames goes by its stillest moment
      eq([[], [4], [5, 1], [9, 1, 2, 8]].map(StudioScene.kit.whileDown), [[], [4], [1], [1, 2]], "the speeds that count while a foot's down");
      const wordsOf = (b, x, strong) => StudioScene.fixWords(["Loki", "Circe"], b, x, strong).join(" "), calm = {under: 0, over: 0, flips: 0, jitter: 10}, sunk = {...calm, under: 9};
      eq(wordsOf([sunk, calm], [calm, calm]), "Loki went through the floor in places, and that's mended.", "what the fixes mended, in words");
      eq(StudioScene.fixWords(["Loki"], [{...calm, flips: 2}], [calm], false, [{flips: false}]).join(" "), "Loki turned round suddenly in places: Undo sudden turns mends that.", "(813) not mended with its tick off");
      eq(wordsOf([sunk, calm], [sunk, calm]), "Loki went through the floor in places: Never through the floor mends that.", "and what would mend the rest");
      eq([wordsOf([calm, calm], [calm, {...calm, jitter: 60}]).includes("more smoothing"), wordsOf([calm, calm], [calm, {...calm, jitter: 60}], true)], [true, ""], "more smoothing suggested only while there's more to have");
      // (1089) holding feet still costs a steady copy a little shaking: said, rather than left to read as the choices making it worse
      const fig = (j, s) => ({...calm, jitter: j, slide: s, planted: 3}), noted = (b, x) => /a little more, from holding their feet still/.test(StudioScene.fixFigures(b, x));
      eq([noted(fig(9.4, 24.1), fig(12.2, 3.5)), noted(fig(114, 55), fig(77, 1)), noted(fig(9.4, 3), fig(12.2, 3.5)), noted(calm, fig(12, 0))], [true, false, false, false], "only where that's why");
      ok(!/mended/.test(StudioScene.fixWords(["Loki"], [{...calm, over: 0.9}], [{...calm, over: 0.49}], false, [{carry: true, floor: true}]).join(" ")), "not said to be mended while they're off the floor half the time (2133)");
      const up = {...calm, over: 0.9}, tipOf = (...on) => StudioScene.fixWords(on.map((_, k) => ["Loki", "Circe"][k]), on.map(() => up), on.map(() => up), false, on).join(" ").split(": ")[1];
      eq([tipOf({floor: false, carry: false}), tipOf({floor: true, carry: false}), tipOf({floor: true, carry: true}), tipOf({floor: true}), tipOf({floor: true, carry: false}, {floor: false, carry: true})],
        ["Never through the floor mends that.", "Keep feet on the floor mends that.", "it may be a jump, so it's left.", "it may be a jump, so it's left.", "Never through the floor mends that."], "(907) the note names a fix that isn't on yet");
      const keptFix = [store.get("scFix", null), store.get("scMvFeet", null)], begin = (fix, feet) => { store.set("scFix", fix); store.set("scMvFeet", feet); const {floor, feet: planted, carry} = StudioScene.fixChoices(); return [floor, planted, carry]; };
      eq([begin({flips: true, smooth: "normal"}, false), begin({flips: true, smooth: "normal"}, true), begin({floor: true, feet: false}, false), begin({}, false)],
        [[false, false, false], [true, true, true], [true, false, false], [true, true, false]], "(910) 8.64's one feet tick, unticked, is carried over to both fixes");
      begin({flips: true}, false); store.set("scMvFeet", true);
      eq([StudioScene.fixChoices().floor, StudioScene.fixChoices().carry], [false, true], "and only once: the ticks are apart after that");
      ["scFix", "scMvFeet"].forEach((k, q) => keptFix[q] === null ? localStorage.removeItem("s2t." + k) : store.set(k, keptFix[q]));
      const small = {...sk, t: sk.t.map(v => v.map(c => c * 0.6))}, ms = StudioScene.smoothFix({sk: small, start0: small}, m0, {floor: true, smooth: "normal"});
      eq([Math.min(...ms.lift), Math.max(...ms.lift)].map(v => Math.abs(v) <= 2), [true, true], "a child-sized body stands on the floor too (" + Math.min(...ms.lift) + ")");
      await closeScene();
    });

    await check("Studio: a copied movement faces the camera as the person does, shot by shot, and stays in view", async () => {
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && StudioScene.state.scene.sims.length === 1, "Arthur in the scene");
      const bones = [["pelvis", -1, [0, 0, 1]], ["l_thigh", 0, [-0.08, 0, -0.05]], ["l_calf", 1, [0, 0, -0.45]], ["l_foot", 2, [0, 0, -0.43]], ["l_toe", 3, [0, 0.12, -0.054]],
                     ["r_thigh", 0, [0.08, 0, -0.05]], ["r_calf", 5, [0, 0, -0.45]], ["r_foot", 6, [0, 0, -0.43]], ["r_toe", 7, [0, 0.12, -0.054]],
                     ["spine1", 0, [0, 0, 0.15]], ["spine2", 9, [0, 0, 0.15]], ["head", 10, [0, 0, 0.3]],
                     ["l_upperarm", 10, [-0.18, 0, 0.1]], ["l_forearm", 12, [0, 0, -0.28]], ["l_hand", 13, [0, 0, -0.26]],
                     ["r_upperarm", 10, [0.18, 0, 0.1]], ["r_forearm", 15, [0, 0, -0.28]], ["r_hand", 16, [0, 0, -0.26]]];
      const sk = {names: bones.map(b => b[0]), at: Object.fromEntries(bones.map((b, i) => [b[0], i])), parent: bones.map(b => b[1]), t: bones.map(b => b[2]), q: bones.map(() => [0, 0, 0, 1])};
      // (a person standing, as the pose model gives them: metres from the hips, x to the picture's right, y down, z away;
      // turned by th from facing the camera)
      const J = [[0, -0.62, -0.08], [0.03, -0.66, -0.07], [0.03, -0.66, -0.07], [0.04, -0.66, -0.06], [-0.03, -0.66, -0.07], [-0.03, -0.66, -0.07], [-0.04, -0.66, -0.06], [0.07, -0.64, 0], [-0.07, -0.64, 0],
                 [0.02, -0.57, -0.07], [-0.02, -0.57, -0.07], [0.18, -0.45, 0], [-0.18, -0.45, 0], [0.22, -0.18, 0], [-0.22, -0.18, 0], [0.24, 0.08, -0.02], [-0.24, 0.08, -0.02],
                 [0.25, 0.13, -0.03], [-0.25, 0.13, -0.03], [0.24, 0.14, -0.04], [-0.24, 0.14, -0.04], [0.23, 0.12, -0.04], [-0.23, 0.12, -0.04], [0.1, 0, 0], [-0.1, 0, 0],
                 [0.1, 0.42, -0.01], [-0.1, 0.42, -0.01], [0.1, 0.82, 0.02], [-0.1, 0.82, 0.02], [0.1, 0.86, 0.06], [-0.1, 0.86, 0.06], [0.11, 0.88, -0.1], [-0.11, 0.88, -0.1]];
      const person = th => J.map(([x, y, z]) => [x * Math.cos(th) - z * Math.sin(th), y, x * Math.sin(th) + z * Math.cos(th), 1]);
      const pts = [...Array.from({length: 10}, () => person(0.5)), ...Array.from({length: 10}, () => person(-0.3))];
      pts.cuts = new Set([10]);
      const m = StudioScene.motionFrom({sk, start0: sk}, pts, true, false);
      eq([m.turn[5], m.turn[15]], [500, -300], "turned from the camera as they are in each shot, not counted from the first frame and carried across the cut");
      eq(m.cuts, [10], "the cut kept with the movement, so playing it doesn't blend across it");
      const fx = StudioScene.smoothFix({sk, start0: sk}, m, {flips: true, smooth: "normal"});
      eq([fx.turn[5], fx.turn[15]], [500, -300], "Smooth and fix leaves a cut's change of angle alone");
      const back = [...Array.from({length: 10}, () => person(3.0)), ...Array.from({length: 10}, () => person(-3.0))];
      back.cuts = new Set([10]);
      // (963, 973) a clip's track all the way to a movement: knees bent and forward, the ankles short in the picture (sat) or long (dancing)
      const bentLegs = (down, fwd) => { const bent = J.map(v => v.slice());   // (0.12 and 0.32: on a chair; 0.26 and 0.22: dancing, knees bent, as the Hiplet clip reads)
      for (const [k, a, he, to] of [[25, 27, 29, 31], [26, 28, 30, 32]]) { bent[k][1] = down; bent[k][2] = -fwd; bent[a][1] = 0.6; bent[a][2] = -0.3; bent[he][1] = 0.64; bent[he][2] = -0.26; bent[to][1] = 0.66; bent[to][2] = -0.42; } return bent; };
      const fromAbove = P => P.map(([x, y, z]) => [x, y * Math.cos(0.5) - z * Math.sin(0.5), z * Math.cos(0.5) + y * Math.sin(0.5)]);   // (a camera looking down nearly 30 degrees)
      const danced = (knee, seat = true, dancer = knee > 0.11, sure = 1) => {   // (knee: how far the knees are below the hips in the picture; the ankles are 0.3 below them)
        const img = J.map(([x, y], i) => [0.5 + x * 0.3, i === 27 || i === 28 ? 0.8 : i > 24 ? 0.5 + knee : i > 22 ? 0.5 : 0.5 + y * 0.4]), was = StudioScene.kit.CAPTURE.seat;
        const tr = {metric: true, aspect: 1.5, cuts: new Set(), f: Array.from({length: 40}, () => ({img, w: (dancer ? bentLegs(0.26, 0.22) : knee > 0.11 ? fromAbove(bentLegs(0.05, 0.33)) : bentLegs(0.12, 0.32)).map(([x, y, z], i) => [x, y, z, i === 25 || i === 26 ? sure : 1])}))};
        StudioScene.kit.CAPTURE.seat = seat;
        try { return JSON.stringify(StudioScene.motionFrom({sk, start0: sk}, StudioScene.cleanTrack(tr), true, false)); } finally { StudioScene.kit.CAPTURE.seat = was; }
      };
      // (1015: the real clips' figures. The dancer's legs measure 0.69 to 0.79 in the picture, the sitter's 0.38 to 0.55)
      ok(danced(0.123) === danced(0.123, false) && danced(0.132) === danced(0.132, false), "a dancer with bent knees isn't sat down");
      ok(danced(0.08) !== danced(0.08, false), "someone really sitting is");
      {   // (9.13) legs held wide apart and straight aren't bent knees, as a low sitter's and a squatter's are
        const wide = J.map(v => v.slice()), low = J.map(v => v.slice()); for (const [s, k, a] of [[J[23][0] > J[24][0] ? 1 : -1, 25, 27], [J[23][0] > J[24][0] ? -1 : 1, 26, 28]]) {
          const h = J[k - 2]; wide[k] = [h[0] + s * 0.32, h[1] + 0.3, h[2]]; wide[a] = [h[0] + s * 0.63, h[1] + 0.58, h[2]]; low[k] = [h[0] + s * 0.32, h[1] + 0.3, h[2]]; low[a] = [h[0] + s * 0.2, h[1] + 0.6, h[2] + 0.3];
        }
        const bent = P => StudioScene.motionFrom({sk, start0: sk}, StudioScene.cleanTrack({metric: true, cuts: new Set(), f: Array.from({length: 40}, () => ({w: P.map(v => [...v, 1])}))}), true, false).report.bent;
        ok(bent(wide) < 0.1 && bent(low) > 0.9, `a straddle ${bent(wide)}, knees bent ${bent(low)}`);
      }
      // (28 Dec) the player's word in place of the guess: sitting all through, whatever the legs look like (straight, out of the picture), or standing
      // (its legs lie along each bone's own y, as the game's do: the knees' limits are measured from that)
      const legSk = S3.copySk(sk); for (const s of ["l_", "r_"]) { legSk.q[sk.at[s + "thigh"]] = [0, -Math.SQRT1_2, Math.SQRT1_2, 0]; legSk.t[sk.at[s + "calf"]] = [0, 0.45, 0]; legSk.t[sk.at[s + "foot"]] = [0, 0.43, 0]; }
      const told = (sits, legs, seen = 1) => { const pts = StudioScene.cleanTrack({metric: true, cuts: new Set(), f: Array.from({length: 40}, () => ({w: legs.map(([x, y, z], i) => [x, y, z, i > 24 ? seen : 1])}))}); if (sits) pts.sits = sits;
        const m = StudioScene.motionFrom({sk: legSk, start0: legSk}, pts, false, false), k0 = S3.copySk(legSk), n = m.bones.length;
        m.bones.forEach((x, j) => { k0.q[k0.at[x]] = m.q.slice(4 * (20 * n + j), 4 * (20 * n + j) + 4).map(v => v / 10000); });
        const W = S3.world(k0), at = x => W[sk.at[x]].t, [h, k, a] = ["l_thigh", "l_calf", "l_foot"].map(at); return [k[2] > h[2] - 0.15 && k[1] > h[1] + 0.3, a[2] < k[2] - 0.8 * Math.hypot(...a.map((v, c) => v - k[c]))]; };
      eq([told("sit", J), told("sit", J, -1), told("", J), told("stand", bentLegs(0.12, 0.32)), told("sit", bentLegs(0.12, 0.32))], [[true, true], [true, true], [false, true], [false, true], [true, true]], "sitting or standing all through, as told");
      // (1032) all the way through too: legs the model isn't sure of, and the words for it. (1036) said without the figures the box gives below
      ok(danced(0.08, true, false, 0.2) === danced(0.08, false, false, 0.2), "nor is someone whose legs can't be seen");
      const rl = StudioScene.kit.reportLine, rep = {err3: 0.05, err2: 0.04, limits: 0, hits: 0, slide: 0.02, planted: 9, jitter: 0.05, frames: 40, dimLegs: JSON.parse(danced(0.08, true, false, 0.2)).report.dimLegs};
      ok(rep.dimLegs === 1 && /Their legs were hard to see in 100% of it, so the Sim's legs may not match\./.test(rl(rep, false, false)), rl(rep, false, false));
      eq([/slid|shook/.test(rl(rep, false, false)), /Planted feet slid \d+ cm a second, and joints shook 5\.0 cm\./.test(rl(rep, false)), JSON.parse(danced(0.08)).report.dimLegs], [false, true, 0], "one figure for the sliding");
      // (1057) one leg, and the capture helper's, whose legs are whole whether they're in the picture or not
      const side = JSON.parse((() => { const img = J.map(([x, y]) => [0.5 + x * 0.3, 0.5 + y * 0.4]), low = img.map(([x, y], i) => [x, i > 26 ? 1.2 : y]);
        return JSON.stringify([[img, 0.2], [low, 1]].map(([pic, v]) => StudioScene.motionFrom({sk, start0: sk}, StudioScene.cleanTrack({metric: true, aspect: 1.5, cuts: new Set(), f: Array.from({length: 40}, () => ({img: pic, w: J.map(([x, y, z], i) => [x, y, z, i === 26 ? v : 1])}))}), true, false).report)); })());
      const saidOf = r => (rl({...rep, dimLegs: 0, ...r}, false, false).match(/(One leg|Their (feet|legs))[^.]*\./g) || []).join(" ");
      eq(side.map(r => saidOf({dimLegs: r.dimLegs, dimLeg: r.dimLeg, feetOut: r.feetOut})), ["One leg was hard to see in 100% of it, so that leg may not match.", "Their feet were out of the picture in 100% of it, so the Sim's legs may not match."], "one leg, and feet out of the picture");
      // (1079) in the window too, and not said twice where the legs were out of view as well. (1080) standing still for 40 frames is 37 steps between them a foot, the first and last left out
      const window1 = StudioScene.motionFrom({sk, start0: sk}, StudioScene.cleanTrack({aspect: 1.5, cuts: new Set(), f: Array.from({length: 40}, () => ({img: J.map(([x, y], i) => [0.5 + x * 0.3, i > 26 ? 1.2 : 0.5 + y * 0.4]), w: person(0)}))}), true, false).report;
      eq([window1.feetOut, saidOf({feetOut: 1, unseenLegs: 1}), side[0].planted], [1, "Their legs were out of view in 100% of it, so the Sim's legs stay as last seen, easing to standing.", 74], "feet out of the picture, and feet planted");
      // (1051) the back is held up in the movement made, where the hips were a guess
      const thrown = on => { const pts = StudioScene.cleanTrack({metric: true, aspect: 1.5, cuts: new Set(), f: Array.from({length: 40}, () => ({img: J.map(([x, y]) => [0.5 + x * 0.3, 0.5 + y * 0.4]), w: J.map(([x, y, z], i) => i < 23 ? [x, y * 0.6, z + y * 0.8, 1] : [x, y, z, 1])}))});
        pts.guessed = pts.map(() => on); return JSON.stringify(StudioScene.motionFrom({sk, start0: sk}, pts, true, false)); };
      ok(thrown(true) !== thrown(false), "a guessed back, far over");
      ok(danced(0.106) !== danced(0.106, false) && danced(0.14, true, false) !== danced(0.14, false, false), "(973) and so is someone sitting, from the front, and from well above");
      const mb = StudioScene.motionFrom({sk, start0: sk}, back, true, false);
      ok(Math.abs(mb.turn[10] - mb.turn[9] - 283) < 5, "from nearly facing away to nearly facing away the other side: the short way round (" + (mb.turn[10] - mb.turn[9]) + ")");
      // (0.58) the frames the second look looks at again: a body collapsed in the picture, an arm too long, a wrist that
      // leaps out and straight back, and a short gap where no one was found; a fast steady arm swing isn't one
      const img = (f, edit) => { const P = J.map(([x, y]) => [0.5 + x * 0.3 + 0.001 * f, 0.5 + y * 0.3]); edit?.(P); return {img: P, w: person(0)}; };
      const fr = Array.from({length: 30}, (_, f) => f === 25 ? null : img(f, P => {
        if (f === 10) for (const q of P) { q[0] = 0.5 + (q[0] - 0.5) * 0.3; q[1] = 0.5 + (q[1] - 0.5) * 0.3; }
        if (f === 15) { P[15][1] = P[13][1] + 0.4; }   // (forearm about three times as long)
        if (f === 20) for (const i of [12, 14, 16]) P[i][0] += 0.15;   // (the right arm out and straight back, its lengths unchanged)
        if (f >= 3 && f <= 6) { P[15][0] += 0.03 * (f - 3); P[13][0] += 0.015 * (f - 3); }   // (a steady swing)
      }));
      const sf = StudioScene.suspectFrames({f: fr, cuts: new Set()}, 1000, 1000);
      eq(sf.todo.map(f => [f, sf.why[f]]), [[10, "collapsed"], [15, "limb"], [20, "leap"], [25, "gap"]], "collapsed, too long, a leap and a gap; not the steady swing");
      // (634) someone lost, then one lone frame lying flat and another a body's own size: both looked at again, and neither
      // counts as finding them, so the frames after the last real one are looked for one by one from there
      const lone = Array.from({length: 40}, (_, f) => f < 15 ? img(f) : f === 24 ? img(f, P => { for (const q of P) q[1] = 0.5 + (q[1] - 0.5) * 0.1; }) : f === 34 ? img(f) : null);
      const sl = StudioScene.suspectFrames({f: lone, cuts: new Set()}, 1000, 1000);
      eq([sl.why[24], sl.why[34], sl.good[34], sl.why[15], sl.why[23], sl.dir[15]], ["collapsed", "alone", false, "tail", "tail", 1], "a lone find isn't someone found");
      // (931) turned over in the last frames before they go behind someone: looked at again; upside down for longer, or with no absence after, isn't
      const over = P => { for (const q of P) q[1] = 1 - q[1]; }, goes = (from, to, gone = 12) => StudioScene.suspectFrames({f: Array.from({length: 45}, (_, f) => f > to && f <= to + gone ? null : img(f, f >= from && f <= to ? over : null)), cuts: new Set()}, 1000, 1000).why;
      eq([goes(18, 20).map((x, f) => x === "leaving" ? f : 0).filter(Boolean), goes(2, 20).includes("leaving"), goes(18, 20, 3).includes("leaving")], [[18, 19, 20], false, false], "the last frames before a long absence");
      // (28 Dec) turned over from one frame to the next, or out of nowhere, for under a second: the other dancer, or a guess. A cartwheel, a handstand and a quick bow are turned into
      const spun = (n, at) => { const q = Array.from({length: n}, (_, f) => { const a = at(f); if (a === null) return null; const [r, bow] = [].concat(a, 0), p = person(0).map(([x, y, z, v]) => {
        const c = Math.cos(r * Math.PI / 180), s = Math.sin(r * Math.PI / 180), d = Math.cos(bow * Math.PI / 180), e = Math.sin(bow * Math.PI / 180), X = x * c - y * s, Y = x * s + y * c; return [X, Y * d - z * e, Y * e + z * d, v]; });
        return {img: p.map(v => [0.5 + v[0] * 0.3, 0.5 + v[1] * 0.3]), w: p}; });
        const w = StudioScene.suspectFrames({f: q, cuts: new Set()}, 1000, 1000).why.map((x, f) => x === "turned" ? f : -1).filter(f => f >= 0); return w.length ? [w[0], w.at(-1), w.length] : []; };
      eq([spun(45, f => f >= 18 && f < 28 ? 180 : 0), spun(45, f => f >= 10 && f < 22 ? null : f >= 22 && f < 27 ? 180 : 0), spun(60, f => f >= 10 && f < 22 || f >= 30 && f < 42 ? null : f >= 22 && f < 30 ? 170 : 0)],
         [[18, 27, 10], [22, 26, 5], [22, 29, 8]], "turned over in the middle, after an absence, and between two");
      eq([spun(45, f => f >= 15 && f < 30 ? 24 * (f - 15) : 0), spun(60, f => f < 10 ? 0 : f < 18 ? 22 * (f - 9) : f === 25 ? 0 : f < 45 ? 180 : Math.max(0, 180 - 22 * (f - 45))),
          spun(45, f => [0, f < 10 ? 0 : f < 15 ? 27 * (f - 9) : f < 22 ? 135 : Math.max(0, 135 - 27 * (f - 22))]), spun(45, f => f < 10 ? 180 : 0), spun(45, f => f >= 10 && f < 40 ? 180 : 0), spun(90, f => f % 15 < 6 ? 180 : 0)],
         [[], [], [], [0, 9, 10], [], []], "a cartwheel, a handstand with one frame misread, a bow, a wrong start, one that lasts, and one who keeps doing it");
      // (1531) real ones faster than that are passed through: a flip at 640 degrees a second, a handstand kicked up in a fifth of a second and held for half, a very quick bow
      eq([spun(45, f => f >= 15 && f < 24 ? 43 * (f - 14) % 360 : 0), spun(45, f => f < 10 ? 0 : f < 13 ? 60 * (f - 9) : f < 21 ? 180 : Math.max(0, 180 - 60 * (f - 20))),
          spun(45, f => [0, f < 10 ? 0 : f < 13 ? 47 * (f - 9) : f < 16 ? 141 : Math.max(0, 141 - 47 * (f - 15))])], [[], [], []], "a fast flip, a kicked handstand and a quick deep bow stay");
      // (28 Dec) out of sight for a while in the middle: upright and turned the short way between, arms and legs that come back elsewhere out of view; where they come back as they were, they stay
      const bowed = (th, a) => person(th).map(([x, y, z, v], i) => i < 23 ? [x, y * Math.cos(a) - (a && i > 12 ? 0.4 : 0), z + y * Math.sin(a), v] : [x + (a && i > 24 ? 0.3 : 0), y, z, v]);
      const hid = (A, B, n) => StudioScene.cleanTrack({metric: true, cuts: new Set(), f: Array.from({length: 60}, (_, f) => f < 12 ? {w: A} : f < 12 + n ? null : {w: B})});
      const looks = p => { const up = [0, 1, 2].map(c => p[11][c] + p[12][c] - p[23][c] - p[24][c]), hip = Math.hypot(...[0, 1, 2].map(c => p[23][c] - p[24][c])) / Math.hypot(J[23][0] - J[24][0], J[23][1] - J[24][1], J[23][2] - J[24][2]); return [-up[1] / Math.hypot(...up) > 0.98, hip > 0.95, p[15][3] < 0, p[27][3] < 0]; };
      eq([hid(bowed(0, 1), bowed(3, 0), 30)[27], hid(bowed(0.2, 0), bowed(0.2, 0), 30)[27]].map(looks), [[true, true, true, true], [true, true, false, false]], "a long absence: standing easily between, or as they were");
      eq(hid(bowed(0, 1), bowed(3, 0), 8).slice(12, 20).some(p => p[15][3] < 0 || p[27][3] < 0), false, "a short one is filled as before");
      // (902) someone much smaller for six frames, a body's own shape, is marked so, to be looked at where they are; for one frame, or lying flat, isn't
      const shrink = P => { for (const q of P) { q[0] = 0.5 + (q[0] - 0.5) * 0.3; q[1] = 0.5 + (q[1] - 0.5) * 0.3; } };
      const far = StudioScene.suspectFrames({f: Array.from({length: 30}, (_, f) => img(f, f >= 20 && f < 26 ? shrink : null)), cuts: new Set()}, 1000, 1000);
      eq([sf.small[10], sl.small[24], far.small.lastIndexOf(true) - far.small.indexOf(true) + 1, far.why[22]], [false, false, 6, "collapsed"], "really that small for a while, not for one frame");
      // (902) people the model was hardly ever sure of aren't shown (two stage lights), unless they were clicked; a point
      // outside the picture doesn't count against anyone, and only runs of frames count as clearly there
      const sure = (v, edit) => { const P = img(0, edit); P.w = P.w.map(q => [q[0], q[1], q[2], typeof v === "function" ? v(P.w.indexOf(q)) : v]); return P; };
      const track = (fs, more) => ({f: fs, seen: fs.filter(Boolean).length / fs.length, ...more}), K = StudioScene.kit;
      const lights = track(Array.from({length: 40}, (_, f) => f < 20 ? sure(f < 3 ? 0.5 : 0.25) : null)), dancer = track(Array.from({length: 40}, (_, f) => f % 9 ? sure(0.55) : null));
      const head = track(Array.from({length: 40}, (_, f) => f % 4 ? sure(0.6) : null)), clicked = track(lights.f, {pick: 0});
      const waistUp = track(Array.from({length: 40}, () => sure(i => i >= 23 ? 0 : 0.9, P => { for (let i = 23; i < 33; i++) P[i][1] = 1.2; })));
      // (1812) someone the body calls facing the camera is never turned round for want of a face: nothing's even looked at
      {
        const one = {w: Array.from({length: 33}, (_, i) => [i % 2 ? -0.15 : 0.15, i < 11 ? -0.6 : i < 23 ? -0.45 : i < 25 ? 0 : 0.6, 0, 1]), img: Array.from({length: 33}, (_, i) => [i % 2 ? 0.45 : 0.55, 0.2 + i / 60, 0])};
        const other = {...one, w: one.w.map(q => [-q[0], q[1], q[2], q[3]])}, facing = p => Math.abs(K.M.wrap(K.M.bodyFrame(p.w).heading + Math.PI / 2)) < 1;
        eq([[one, other].map(facing).sort(), await K.facingCheck({videoWidth: 640, videoHeight: 360}, {f: Array(40).fill(facing(one) ? one : other)}, 0, 1 / 15)], [[false, true], {looked: 0, turned: 0, stretches: 0}], "someone facing the camera stays so when their face can't be made out (1812)");
        // (1812) turned round by the player: left and right swapped with the depth, the hands too, a part's ends moved to where the reading itself turned, and back again
        const tr = {f: Array.from({length: 45}, (_, f) => f < 12 || f >= 33 ? one : other), cuts: new Set(), hands: Array(45).fill({l: "L", r: "R"})}, d = Object.assign(Array.from({length: 45}, () => ({l: 1, r: 2, lSeen: true, rSeen: false})), {handsSeen: [1, 0]});
        const whole = {...tr, f: Array(45).fill(one)}, all = K.turnRound(whole), part = K.turnRound(tr, d, 15, 30), twice = K.turnRound(all.track);
        eq([all.track.f.some(p => facing(p) === facing(one)), JSON.stringify(twice.track.f[7].w.map(q => q.map(v => v + 0))) === JSON.stringify(one.w), all.track.hands[0]], [false, true, {l: "R", r: "L"}], "turned round all through, and back");
        eq([part.a, part.b, new Set(part.track.f.map(facing)).size, part.detail[20], part.detail[5], part.detail.handsSeen, part.track.hands[5]], [12, 33, 1, {l: 2, r: 1, lSeen: false, rSeen: true}, {l: 1, r: 2, lSeen: true, rSeen: false}, [1, 0], {l: "L", r: "R"}], "a part of it, to where the reading turned about");
        // (2207) with the camera's own turn taken out of the points, turned about in the camera's view: 40 degrees on, once off by 80
        const cam = 40 * Math.PI / 180, B = [[Math.cos(cam), 0, Math.sin(cam)], [0, 1, 0], [-Math.sin(cam), 0, Math.cos(cam)]], by = q => [0, 1, 2].map(r => B[r][0] * q[0] + B[r][1] * q[1] + B[r][2] * q[2]);
        const heading = p => K.M.bodyFrame(p.w).heading, plain = K.turnRound({f: Array(20).fill(one)}).track.f[9], seen = {...one, w: one.w.map(q => [...by(q), q[3]])}, right = plain.w.map(q => [...by(q), q[3]]);
        const got = K.turnRound({f: Array(20).fill(seen), back: Array(20).fill(B)}).track.f[9].w;
        ok(got.every((q, i) => q.every((v, k) => Math.abs(v - right[i][k]) < 1e-9)) && Math.abs(K.M.wrap(heading({w: got}) - heading(seen))) > 3, "turned round with a camera that had turned (2207)");
        const flick = K.turnRound({f: Array.from({length: 45}, (_, f) => f === 9 || (f > 20 && f < 25) ? other : one), cuts: new Set()});
        eq(new Set(flick.track.f.map(facing)).size, 1, "a few frames read the right way already stay so");
        // (three badly read frames in a row, by way of a side view: they once swapped which half counted as the wrong one)
        const at = deg => { const t = deg * Math.PI / 180; return {...one, w: one.w.map(([x, y, z, v]) => [x * Math.cos(t) - z * Math.sin(t), y, x * Math.sin(t) + z * Math.cos(t), v])}; };
        const odd = K.turnRound({f: [...Array(30).fill(at(4)), at(169), at(39), at(89), at(179), ...Array(22).fill(at(6))], cuts: new Set()}).track.f;
        eq([...odd.slice(0, 30), ...odd.slice(34)].filter(p => facing(p) === facing(one)).length, 0, "both sides of a misread moment turned round");
        eq([one.w[25], K.turnRound({f: [one]}).track.f[0].w[26]].map(q => q.map(v => v + 0)), [one.w[25], one.w[25]], "the left knee is the right one, where it was");
      }
      eq(K.clearOnes([lights, dancer, head, clicked, waistUp]).map(t => [lights, dancer, head, clicked, waistUp].indexOf(t)), [1, 2, 3, 4], "stage lights are left out; someone found on and off, a clicked one and someone waist-up stay");
      eq([dancer.clear, head.clear, waistUp.clear, lights.clear], [0.8, 0, 1, 0], "how much of it they're clearly there for");
      eq([{seen: 0.25, clear: 0.24}, {seen: 0.9, clear: 0.2}, {seen: 0.9, clear: 0.2, helper: true}, {seen: 0.9}].map(K.hardToSee), [false, true, false, false], "there for a short while but clear all of it isn't hard to make out (946)");
      // (671) a planted foot goes onto its spot and off it over a few frames in the air, stays exactly on it meanwhile, changes from one spot
      // straight to another in even steps, and nothing carries over a cut
      const pin = (from, to, x, spot) => ({from, to, x, spot}), run = (n, ps, cuts) => { const off = new Array(n).fill(null), at = new Array(n).fill(undefined);
        for (const p of ps) for (let f = p.from; f < p.to; f++) { off[f] = [p.x, 0, -0.02]; at[f] = p.spot; } return K.easePins(off, at, cuts).map(v => v && v[0]); };
      const step = xs => Math.max(...xs.slice(1).map((v, f) => Math.abs((v || 0) - (xs[f] || 0)))), one = run(24, [pin(8, 16, 0.1, {})]), two = run(24, [pin(2, 12, 0.1, {}), pin(12, 22, -0.05, {})]);
      eq([one.slice(8, 16).every(v => v === 0.1), one[3], one[20], step(one) < 0.04, two[6] === 0.1, two[17] === -0.05, step(two) < 0.04], [true, null, null, true, true, true, true], "eased in the air, still on the floor");
      eq(run(24, [pin(8, 16, 0.1, {})], new Set([8, 16])).filter(Boolean).length, 8, "not across a cut");
      eq([K.onFloor([0, 0, 0.05], [0.1, 0, -0.02], 0.04), K.onFloor([0, 0, 0.3], [0, 0, -0.02], 0.04), K.onFloor([0, 0, 0.02], [0, 0, -0.03], 0.04)].map(v => +v[2].toFixed(3)), [0.04, 0.28, 0.02], "(987) an eased foot doesn't dip under the floor");
      const zoomed = Array.from({length: 30}, (_, f) => img(f, P => { if (f >= 15) for (const q of P) { q[0] = 0.5 + (q[0] - 0.5) * 2.2; q[1] = 0.5 + (q[1] - 0.5) * 2.2; } }));   // (a cut to a close-up)
      eq(StudioScene.suspectFrames({f: zoomed, cuts: new Set([15])}, 1000, 1000).todo, [], "a close-up after a cut isn't a body too big: sizes go shot by shot");
      // (0.59) upright at full length in the picture, the torso can't lean far back: depth the model added is taken off
      const leant = Array.from({length: 12}, (_, f) => person(0).map((q, i) => i <= 22 && f >= 4 && f <= 8 ? [q[0], q[1], q[2] + 0.4, q[3]] : q));
      const fixed = S3.fixDepth(leant), dz = f => (fixed[f][11][2] + fixed[f][12][2]) / 2 - (fixed[f][23][2] + fixed[f][24][2]) / 2;
      ok(Math.abs(dz(6)) < 0.1 && Math.abs(dz(0)) < 0.05, "a torso the model laid back 0.4 m while it stands straight in the picture is put upright (" + dz(6).toFixed(3) + ")");
      const walk = Array.from({length: 20}, () => person(0));
      walk.cuts = new Set(); walk.root = Array.from({length: 20}, (_, f) => [0.015 * f, 2.5 + 0.03 * f]); walk.root.across = true;   // (a camera that moved: across the picture only)
      const w = StudioScene.motionFrom({sk, start0: sk}, walk, true, false);
      ok(Math.abs(w.x[19] - w.x[0] + 285) < 40 && w.y[19] === 0, "across the picture is across the floor, and growing in a moving camera's picture isn't walking (" + [w.x[0], w.x[19], w.y[19]] + ")");
      await closeScene();
    });

    await check("Studio: Copy movement from a video: the dialog, and the pose model runs in the page", async () => {
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && StudioScene.state.scene.sims.length === 1, "Arthur in the scene");
      StudioScene.motionDialog(0);
      await until(() => q("#scMvFile") && q("#scMvUrl") && q("#scMvGet"), "Choose a video, a link and Get it");
      ok(/YouTube/.test(q("#scDialog").textContent), "says to save videos from sites that forbid downloading");
      // (plan 630, 8.64) one box in steps: nothing but the choosing at first, then the photo or video with one main button
      const seen = s => { const el = q(s); return !!el && el.offsetParent !== null; };
      eq([seen("#scMvSteps"), seen("#scMvBody"), seen("#scMvFind"), seen("#scMvUse")], [false, false, false, false], "nothing to press before there's a video");
      const plain = document.createElement("canvas"); plain.width = plain.height = 64; plain.getContext("2d").fillRect(0, 0, 64, 64);
      const dt = new DataTransfer(); dt.items.add(new File([await new Promise(r => plain.toBlob(r, "image/png"))], "A plain photo.png", {type: "image/png"}));
      q("#scMvFileIn").files = dt.files; q("#scMvFileIn").dispatchEvent(new Event("change"));
      await until(() => seen("#scMvFind") && !q("#scMvFind").disabled, "the photo open");
      eq([q("#scMvSteps").children.length, q("#scMvSteps [aria-current]").textContent, seen("#scMvMake"), seen("#scMvUse"), seen("#scMvBack"), seen("#scMvDiscard"), q("#scMvName").textContent], [2, "1The photo", false, false, false, false, "A plain photo"], "a photo has two steps, with one main button");
      const before = JSON.stringify(StudioScene.state.scene), done = StudioScene.state.done.length;
      q("#scMvFind").click();
      await until(() => /No one was found in the photo/.test(q("#scMvProg").textContent), "says no one is in it");
      ok(seen("#scMvFind") && !q("#scMvFind").disabled && q("#scMvBody").dataset.step === "1", "and stays there, to try another");
      q("#scDialog [data-sc-dlg-close]").click();
      eq([q("#scDialog").hidden, JSON.stringify(StudioScene.state.scene) === before, StudioScene.state.done.length - done], [true, true, 0], "closed, with the scene as it was");
      StudioScene.motionDialog(0);
      // hands and face read apart are put together, the head's turn with the face
      const hands = Object.assign([{l: 1, r: 2, face: null, head: 3, lSeen: true}], {handsSeen: [1, 1]}), face = Object.assign([{l: null, r: null, face: 5, head: 6}], {faceSeen: 1});
      eq([{...StudioScene.detailWith(hands, null)[0]}, {...StudioScene.detailWith(null, face)[0]}, {...StudioScene.detailWith(hands, face)[0]}, StudioScene.detailWith(null, null)],
        [{l: 1, r: 2, face: null, lSeen: true}, {l: null, r: null, face: 5, head: 6}, {l: 1, r: 2, face: 5, lSeen: true, head: 6}, null], "hands or face alone, or both");
      const lm = await StudioScene.poseModel();   // (WebAssembly allowed by the page's policy, the model file served)
      ok(lm && typeof lm.detectForVideo === "function", "the pose model is ready");
      lm.close();
      // (49) the models a photo is read with run off the page, and on it where a worker can't start, with the same answers
      const plainPic = document.createElement("canvas"); plainPic.width = 64; plainPic.height = 48;
      const pg = plainPic.getContext("2d"); pg.fillStyle = "#969696"; pg.fillRect(0, 0, 64, 48);
      const cutOut = async () => { const sm = await StudioScene.segModel(), mk = (await sm.segment(plainPic)).categoryMask, cls = [...mk.getAsUint8Array()]; mk.close?.(); return [sm, mk.width, mk.height, cls.length, JSON.stringify(cls)]; };
      const [sm1, ...cut1] = await cutOut(), fm1 = await StudioScene.faceModel(), none1 = (await fm1.detect(plainPic)).faceLandmarks;
      eq([sm1.aside, cut1.slice(0, 3), fm1.aside, none1, fm1.lost()], [true, [64, 48, 3072], true, [], false], "a photo's models in workers of their own");
      const many = Array.from({length: 8}, () => fm1.detect(plainPic).then(() => "answered", e => e.message));
      await many[0]; fm1.close(); sm1.close();   // (closed with the rest still to be answered)
      eq([await Promise.race([many[7], new Promise(r => setTimeout(r, 3000, "still waiting"))]), fm1.lost(), await fm1.detect(plainPic).then(() => "answered", e => e.message)],
        ["closed", true, "the worker stopped"], "closed, it says so and doesn't leave anyone waiting");
      const realWorker = window.Worker, warn = console.warn;
      // (a drawn figure: the models see no person in a drawing, so real photos are compared by hand: studio/README.md, 1088)
      const figure = document.createElement("canvas"); figure.width = figure.height = 256;
      const fg = figure.getContext("2d"), blob = (c, ...a) => { fg.fillStyle = c; fg.beginPath(); fg.ellipse(...a, 0, 0, 7); fg.fill(); };
      fg.fillStyle = "#8fa5b5"; fg.fillRect(0, 0, 256, 256); blob("#3a2415", 128, 88, 48, 56); blob("#d9a383", 128, 100, 36, 46); fg.fillStyle = "#a33"; fg.fillRect(68, 160, 120, 96); fg.fillStyle = "#d9a383"; fg.fillRect(112, 138, 32, 26);
      for (const x of [113, 143]) { blob("#fff", x, 94, 7, 4); blob("#222", x, 94, 3, 3); } blob("#b55", 128, 124, 11, 4); blob("#c08c70", 128, 108, 4, 8);
      const cutOf = async m => { const mk = (await m.segment(figure)).categoryMask, all = JSON.stringify([...mk.getAsUint8Array()]); mk.close?.(); return all; };
      try {
        const sm0 = await StudioScene.segModel(), fromWorker = await cutOf(sm0);
        // (1081) the worker dies on the third picture: the page's own model answers it, the same, and those after it
        let asked = 0; console.warn = () => {};
        window.Worker = function (...a) { const w = new realWorker(...a), post = w.postMessage.bind(w); w.postMessage = (m, give) => { if (m.op === "run" && ++asked === 3) { w.terminate(); setTimeout(() => w.onerror({message: "gone"}), 0); } else post(m, give); }; return w; };
        sm0.close();
        const dying = await StudioScene.segModel(), answers = [];
        for (let k = 0; k < 4; k++) answers.push(await cutOf(dying) === fromWorker);
        eq([answers, asked, dying.lost()], [[true, true, true, true], 3, false], "a worker that dies part-way: the page carries on, with the same answers");
        dying.close(); eq([dying.lost(), await dying.segment(figure).then(() => "answered", e => e.message)], [true, "closed"], "and closed, it's closed");
        // (1081) closed while a model is still starting: it's shut when it gets there, and not kept
        let ended = 0;
        window.Worker = function (...a) { const w = new realWorker(...a), stop = w.terminate.bind(w); w.terminate = () => { ended++; stop(); }; return w; };
        const starting = StudioScene.kit.faceModelOnce(); StudioScene.kit.faceModelClose(); const late = await starting;
        await new Promise(r => setTimeout(r, 0));
        eq([ended, late.lost()], [1, true], "a model still starting when Scene closes is shut");
        // (and one started again meanwhile is the one kept)
        for (const once of [StudioScene.kit.faceModelOnce, StudioScene.kit.segModel]) {
          const first = once(); StudioScene.kit.faceModelClose(); const second = once(), shutOne = await first, still = once() === second, kept = await second;
          eq([shutOne.lost(), still, kept.lost(), await once() === kept], [true, true, false, true], "the one asked for after it is kept");
          StudioScene.kit.faceModelClose();
        }
      } finally { window.Worker = realWorker; console.warn = warn; }
      try {
        window.Worker = function () { throw new Error("no workers here"); }; console.warn = () => {};
        const [sm2, ...cut2] = await cutOut(), fm2 = await StudioScene.faceModel();
        eq([sm2.aside, JSON.stringify(cut2) === JSON.stringify(cut1), fm2.aside, (await fm2.detect(plainPic)).faceLandmarks], [undefined, true, undefined, []], "no workers: the page's own, with the same answers");
        fm2.close(); sm2.close();
      } finally { window.Worker = realWorker; console.warn = warn; StudioScene.workersAgain(); }
      for (let k = errors.length - 1; k >= 0; k--) if (/TensorFlow Lite|XNNPACK/.test(errors[k])) errors.splice(k, 1);   // (MediaPipe's own "INFO" line, written as an error)
      // two people seen in turn, then one: followed by where their hips are; someone in under a fifth of it is dropped
      const pt = (x, y) => [x, y], person = (x, y) => ({w: Array.from({length: 33}, () => [0, 0, 0, 1]), img: Array.from({length: 33}, () => pt(x, y))});
      const frames = [[person(0.2, 0.5), person(0.7, 0.5)], [person(0.72, 0.5), person(0.22, 0.5)], [person(0.24, 0.5)], [person(0.26, 0.5)], [person(0.27, 0.5)], [person(0.28, 0.5)], [person(0.29, 0.5)], [person(0.3, 0.5)], [person(0.31, 0.5)], [person(0.32, 0.5)], [person(0.33, 0.5), person(0.9, 0.1)]];
      const tr = StudioScene.follow(frames);
      eq(tr.length, 2, "people followed (one seen in 2 of 11 frames kept, one in 1 of 11 left out: under 15%)");
      eq(tr[0].f.every(Boolean), true, "the first person in every frame");
      // (0.19) people the frame reader already told apart (by their own close look) are kept apart as they are, and a
      // person lost for a moment and found again in clothes of the same colour is joined back up
      const idp = (id, x, col) => ({...person(x, 0.5), id, col});
      const told = [[idp(0, 0.3, [20, 20, 20]), idp(1, 0.7, [200, 30, 30])], [idp(0, 0.31, [20, 20, 20]), idp(1, 0.69, [200, 30, 30])], [idp(0, 0.32, [20, 20, 20])],
                    [idp(2, 0.33, [22, 20, 20]), idp(1, 0.68, [200, 30, 30])], [idp(2, 0.34, [21, 20, 20]), idp(1, 0.67, [200, 30, 30])]];
      const tt = StudioScene.follow(told);
      eq(tt.length, 2, "two people, the one lost for a frame joined back up");
      eq(tt.map(t => t.f.filter(Boolean).length).sort(), [4, 5], "each in the frames they were seen in");
      // (1072) found again a little differently, people keep last time's numbers; someone new comes after them; another part of the clip counts too
      const crowd = (xs, from = 0) => xs.map(x => ({who: x, f: Array.from({length: 30}, (_, f) => f >= from ? person(x + 0.001 * f, 0.5) : null)})), secs = f => f / 15, K1 = StudioScene.kit;
      const last = K1.whereabouts(crowd([0.2, 0.5, 0.8]), secs), numbered = (xs, from, t = secs) => K1.asNumbered(crowd(xs, from), last, t).map(t2 => t2.who);
      eq([numbered([0.8, 0.21, 0.5]), numbered([0.35, 0.8, 0.2], 12), numbered([0.8, 0.5]), numbered([0.8, 0.2], 0, f => 60 + f / 15)], [[0.21, 0.5, 0.8], [0.2, 0.8, 0.35], [0.5, 0.8], [0.8, 0.2]], "people keep their numbers from one search to the next");
      const clean = StudioScene.cleanTrack({f: [null, ...tr[0].f.slice(1)]});
      // (0.28) a copied face moves the Sim's shapes the way the game's own expressions do: raised brows and a wide-open
      // jaw as its surprise has them (brows negative, jaw positive), lowered brows as its frown, a pucker as its pout
      const up = StudioScene.faceFrom({browInnerUp: 1, browOuterUpLeft: 1, browOuterUpRight: 1, jawOpen: 1, eyeWideLeft: 1});
      ok(up.l_brow < -0.9 && up.r_brow < -0.9 && up.zb_mouth > 0.9 && up.l_eye < 0, "a surprised face: brows up, jaw open, eyes wide (" + JSON.stringify(up) + ")");
      // (0.30) where they look: both eyes turned to the person's left is a look to the Sim's left; up is up
      const gl2 = StudioScene.faceFrom({eyeLookOutLeft: 0.8, eyeLookInRight: 0.8, eyeLookUpLeft: 0.6, eyeLookUpRight: 0.6});
      ok(gl2.look_x > 0.9 && gl2.look_y > 0.8, "a look to their left and up (" + JSON.stringify([gl2.look_x, gl2.look_y]) + ")");
      ok(!StudioScene.state.view || typeof StudioScene.state.view.gaze === "function", "the view can move the eyes");
      // (0.51) cuts: a new picture is a cut; a flash, a lasting change of light and black frames between aren't
      let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      const pic = () => Array.from({length: 64 * 36}, () => 40 + 150 * rnd());
      const P = pic(), Q = pic(), rgba = (base, k, light = 1, add = 0) => { const d = new Uint8ClampedArray(base.length * 4); base.forEach((v, q) => { const y = Math.max(0, Math.min(255, v * light + add + 4 * Math.sin(q + k))); d[4 * q] = d[4 * q + 1] = d[4 * q + 2] = y; d[4 * q + 3] = 255; }); return d; };
      const fr = [];
      for (let k = 0; k < 60; k++) {
        const base = k < 25 ? P : Q, light = k === 8 ? 1.6 : k >= 45 ? 0.45 : 1, add = k === 8 ? 40 : k >= 45 ? 10 : 0;   // (a flash at 8, the light down for good from 45)
        fr.push({t: k / 25, x: k === 35 || k === 36 ? StudioScene.greyOf(new Uint8ClampedArray(64 * 36 * 4)) : StudioScene.greyOf(rgba(base, k, light, add))});   // (black at 35-36)
      }
      eq(fr[35].x, null, "a black frame is left out");
      // (0.52) someone clicked keeps their number through a cut; in a shot with a click, the piece of theirs the click
      // wasn't on (someone the clothes match took after the cut) is someone else
      const body = (x, id, extra = {}) => ({id, col: [[20, 20, 20], null, null, null], w: [], img: Array.from({length: 33}, (_, q) => [x, q >= 23 ? 0.5 : q >= 11 ? 0.3 : 0.2]), ...extra});
      const fk = Array.from({length: 20}, (_, f) => f < 10 ? [body(0.3, 100), body(0.5, 0)] : f < 15 ? [body(0.3, 100), body(0.7, 0), body(0.5, 101)] : [body(0.3, 100), body(0.5, 0, f === 15 ? {pinned: true} : {}), body(0.7, 101)]);
      Object.assign(fk, {cuts: new Set([10]), picked: new Set([0]), pinned: new Map([[15, [0]]])});
      const tk = StudioScene.follow(fk), mine = tk.find(t => t.pick === 0);
      ok(mine && tk[0] === mine, "the clicked person comes first");
      eq(mine.f.map(p => p ? p.img[23][0] : null), [...Array(10).fill(0.5), ...Array(5).fill(null), ...Array(5).fill(0.5)], "theirs where they were clicked, not the one wrongly given their number after the cut");
      eq(StudioScene.cutsFrom(fr), [0.999], "the one new picture is the one cut: not the flash, the black frames or the light going down");
      {   // (2306, 2307) each cut on the frame the picture changes most, one either side of where it was worked out to be
        const old = new Uint8Array(40).fill(20), late = Uint8Array.from({length: 40}, (_, q) => q % 2 ? 200 : 90), pics = new Map([...Array(14).keys()].map(f => [f, (f < 8 ? old : late).map(x => x + f % 2)]));
        eq([[7], [8], [9], [8, 9], []].map(c => StudioScene.sharpestCuts(c, pics)), [[8], [8], [8], [8], []], "marked a frame early or late, or twice: the new shot's first frame");
        eq([[6, 9], [8, 10], [7, 9], [6, 8]].map(c => StudioScene.sharpestCuts(c, pics)), [[6, 8], [8, 10], [8], [6, 8]], "two put in close together aren't moved side by side");
        const two = new Map([...pics].map(([f, L]) => [f, f < 9 ? L : L.map(x => 255 - x)]));   // (the picture changes at 8 and at 9)
        eq([[8, 10], [7, 10]].map(c => StudioScene.sharpestCuts(c, two)), [[8, 10], [7, 9]], "nor where the picture changes there");
        const still = new Map([...Array(14).keys()].map(f => [f, new Uint8Array(40).fill(20 + (f >= 5) * 3 + (f >= 6) * 4 + (f >= 7) * 3)]));
        eq(StudioScene.sharpestCuts([5, 7], still), [5, 7], "nor made one, where nothing plainly changes between them");
        let seed = 7; const rnd = m => (seed = (seed * 1103515245 + 12345) % 2147483648) % m, wrong = [];
        for (let t = 0; t < 3000; t++) {   // (three and more close together, on any pictures)
          let at = 1 + rnd(3); const c = Array.from({length: 3 + rnd(3)}, () => (at += 2 + rnd(3))), P = new Map([...Array(26).keys()].map(f => [f, new Uint8Array(4).fill(rnd(200))])), got = StudioScene.sharpestCuts(c, P);
          if (got.some((x, k) => k && x - got[k - 1] < 2)) wrong.push([c, got]);
        }
        eq(wrong.slice(0, 2), [], "however many there are");
        // (2317) a click near a shot's end names them from its start, back to a click before it; a number someone else had there is left to them
        const ids = [[0], [100], [100, 0], [0], [100, 5], [100]], named = (pinned, start = 1) => { const F = Object.assign(ids.map(r => r.map(id => ({id}))), {pinned: new Map(pinned)}); StudioScene.sameBefore(F, start, 5, 100, 0); return F.map(r => r.map(p => p.id)); };
        eq(named([]), [[0], [0], [0, 100], [0], [0, 5], [100]], "clicked at the end, theirs from the start of the shot");
        for (const who of [0, 100]) eq(named([[2, [who]]]), ids, "but nothing before it where either was clicked earlier in the shot: they've changed places since (2320)");
        eq(named([[0, [0]]]), [[0], [0], [0, 100], [0], [0, 5], [100]], "a click in the shot before doesn't matter");
        // and no look at anyone from the other shot is taken as theirs: a stranger alone, then two others
        const A = [1, 0, 0, 0.5], B = [0, 1, 0, 0.5], C2 = [0, 0, 1, 0.5], seen2 = (f, id, x, L) => ({...body(x, id), ...(f % 5 === 1 ? {look: L} : {})});
        const shots = Object.assign(Array.from({length: 40}, (_, f) => f < 17 ? [seen2(f, 0, 0.5, A)] : [seen2(f - 17, 0, 0.3, B), seen2(f - 17, 1, 0.7, C2)]), {cuts: new Set([17]), picked: new Set(), pinned: new Map()});
        const who3 = StudioScene.whoIsWho(shots);
        ok(!who3[20].some(p => p.id === who3[3][0].id), "the stranger's number is their own: " + JSON.stringify([who3[3], who3[20]].map(P => P.map(p => p.id))));
      }
      const down = StudioScene.faceFrom({browDownLeft: 0.8, browDownRight: 0.8, mouthPucker: 1, eyeBlinkRight: 1});
      ok(down.l_brow > 0.7 && down.zt_mouth > 0.5 && down.r_eye > 0.9 && down.l_eye === 0, "a frown, a pucker and the right eye shut (" + JSON.stringify(down) + ")");
      // (0.20) the camera copied: smoothing that keeps a steady value steady and follows a step; a copied camera track
      // read at a moment in between its frames
      const fe = StudioScene.oneEuro(15);
      ok([1, 1, 1].map(x => fe.f(x)).every(x => x === 1), "a steady value stays steady");
      const st = [0, 0, 0, 10, 10, 10, 10, 10, 10, 10, 10, 10].map(x => fe.f(x));
      ok(st.at(-1) > 9, "a step is followed (got " + st.at(-1).toFixed(2) + ")");
      const S2 = StudioScene.state, keep = S2.scene.camtrack;
      S2.scene.camtrack = {at: 1, fps: 10, pitch: 5, yaw: [0, 1], zoom: [1, 2], px: [0, 1], py: [0, 0], lift: [0, 0]};
      const mid = StudioScene.camTrackAt(1.05);
      eq([+mid.zoom.toFixed(6), +mid.yaw.toFixed(6), mid.pitch, StudioScene.camTrackAt(0.5)], [1.5, 0.5, 5, null], "half way between two frames; nothing before it starts");
      eq(StudioScene.camTrackAt(1.5), null, "nothing after it ends, so camera points work there");
      S2.scene.camtrack = keep;
      eq(clean.length, 11, "a gap filled");
      q("#scDialog [data-sc-dlg-close]").click();
      ok(q("#scDialog").hidden, "closed");
      await closeScene();
    });

    await check("Studio: posing any way round: joint names, rings hidden without a joint, the keys listed", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      eq(StudioScene.jointLabels("head"), ["Nod", "Tilt", "Turn"], "the head nods, tilts and turns");
      eq(StudioScene.jointLabels("l_upperarm"), ["Forwards and back", "Lift and lower", "Twist"], "a shoulder lifts and lowers");
      eq(StudioScene.jointLabels("r_thigh")[1], "Out and in", "a hip goes out and in");
      ok(q("#scGizmo") && q("#scGizmo").hasAttribute("hidden"), "no rings with no joint chosen");
      q("#scKeys").click();
      await until(() => !q("#scDialog").hidden, "the keys");
      ok(/Pin it while you pose the rest/.test(q("#scDialog").textContent) && /Turn the chosen joint/.test(q("#scDialog").textContent), "the posing keys are listed");
      q("#scDialog [data-sc-dlg-close]").click();
      await closeScene();
    });

    await check("Studio: the rebuilt layout: menus open and close, every top-bar choice is still there", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      for (const id of ["scListMenu", "scUndo", "scRedo", "scViewMenu", "scMoveMenu", "scCopy", "scAnim", "scPhoto", "scFileMenu", "scSave", "scSaveNew", "scOpen", "scMoreMenu", "scKeys", "scGameSong", "scMts", "scMade", "scClose"]) ok(q("#" + id), id + " is in the top bar");
      eq(qa("#scTop button").filter(b => !b.closest(".sc-menu-pop") && b.offsetWidth).map(b => b.dataset.scTool ? b.textContent : b.id || b.textContent).join(" "),
         +q("#scTop").dataset.fit < 4 ? "scFileMenu scAddTop scListMenu Select Pose Camera scViewMenu scUndo scRedo scMoveMenu scPhoto scMoreMenu scClose" : "scAddTop scListMenu Select Pose Camera scUndo scRedo scPhoto scMoreMenu scClose", "the top bar's order, in its groups (owner, 28 Dec 2026)");
      eq(qa("#scTop .sc-grp").map(g => g.getAttribute("aria-label")), ["The scene", "Who's in it", "Tools and view", "Movement"], "four groups, named for a screen reader");
      ok(qa("#scTop button").every(b => (b.getAttribute("aria-label") || b.textContent).trim()), "every button has a name");
      ok(q("#scClose").getBoundingClientRect().right <= innerWidth, "× fits on the screen");
      eq(qa("#scMoreMenuPop .sc-narrow [data-sc-do]").map(b => b.dataset.scDo), ["scSave", "scSaveNew", "scNewScene", "scOpen", "scVideos", "scCopy", "scAnim"], "⋯ holds the scene's menu and Movement for a narrow window");
      ok(q('#scMoreMenuPop > [data-studio-guide="scene"]'), "and the guide in any window");
      {   // the ⋯ menu's Quality opens and shuts in place, by its own button
        q("#scMoreMenu").click(); const f = q("#scMoreMenuPop details"), s = f.querySelector("summary"); s.click(); await sleep(30);
        ok(f.open && !q("#scMoreMenuPop").hidden && f.querySelectorAll("[data-sc-quality]").length === 4, "Quality's four choices, the menu still open");
        q("#scMoreMenu").click(); ok(q("#scMoreMenuPop").hidden, "⋯ shuts");
      }
      if (innerWidth >= 1100) ok(+q("#scTop").dataset.fit < 4, `everything on the bar at ${innerWidth} px`);   // (2004)
      { const tops = qa("#scTop button").filter(b => !b.closest(".sc-menu-pop") && b.offsetWidth).map(b => b.getBoundingClientRect().top); ok(Math.max(...tops) - Math.min(...tops) < 12, `one row at ${innerWidth} px`); }
      {   // (1911 to 1913) and in larger text, a long name or a short one; the ⋯ menu inside the window, its first choice in sight with the keyboard on it
        const X = StudioScene, S = X.state, was = S.scene.name, root = document.documentElement.style, sizes = [root.fontSize, root.getPropertyValue("--ts")];
        try {
          for (const [size, name] of [[1.3, "Kk"], [1.5, "Kk"], [1.5, "A long name for a scene, " + "of the whole family at dinner today"]]) {
            root.fontSize = size * 100 + "%"; root.setProperty("--ts", size); S.scene.name = name; X.kit.sideAndTop();
            const mids = qa("#scTop button").filter(b => !b.closest(".sc-menu-pop") && b.offsetWidth).map(b => { const r = b.getBoundingClientRect(); return r.top + r.height / 2; });
            if (innerWidth >= 900) ok(Math.max(...mids) - Math.min(...mids) < 12, `one row at ${innerWidth} px, text ${size}`);
            q("#scMoreMenu").click(); await until(() => document.activeElement?.closest("#scMoreMenuPop") && document.activeElement.offsetWidth, "the keyboard on ⋯'s first choice in sight");
            const r = q("#scMoreMenuPop").getBoundingClientRect(); ok(r.left >= 0 && r.right <= innerWidth, `⋯'s menu inside the window at ${innerWidth} px, text ${size}`);
            q("#scMoreMenu").click();
          }
          // (2023) and by itself, when the text's size changes with Scene open
          S.scene.name = "Kk"; root.fontSize = "100%"; root.setProperty("--ts", 1); X.kit.sideAndTop(); await sleep(60);
          const from = +q("#scTop").dataset.fit, errs = [], hear = e => errs.push(e.message); addEventListener("error", hear);
          try { root.fontSize = "150%"; root.setProperty("--ts", 1.5); await until(() => +q("#scTop").dataset.fit > from || innerWidth >= 1300 || from === 5, "the bar fitted again"); await sleep(60); eq(errs, [], "without an error"); } finally { removeEventListener("error", hear); }
        } finally { root.fontSize = sizes[0]; sizes[1] ? root.setProperty("--ts", sizes[1]) : root.removeProperty("--ts"); S.scene.name = was; X.kit.sideAndTop(); }
      }
      // (Part 7, problem 11) a box gives the focus back to the button that opened it
      q("#scFileMenu").focus(); q("#scFileMenu").click(); q("#scOpen").click();
      await until(() => !q("#scDialog").hidden, "Open or start a scene");
      q("#scDialog [data-sc-dlg-close]").click();
      eq(document.activeElement?.id, "scFileMenu", "the focus back on the scene's name");
      eq(q("#scPhoto").textContent, "Save picture or video", "Save picture or video, the primary button");
      ok(q("#scPhoto").classList.contains("primary"), "Save picture is primary");
      eq(qa("#scViewMenuPop [data-sc-view]").length, 8, "View has the seven views (0.72: Create-a-Sim; B: Game portrait) and the starting view");
      q("#scViewMenu").click();
      ok(!q("#scViewMenu + .sc-menu-pop").hidden, "View opens");
      q("#scCv").dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
      ok(q("#scViewMenu + .sc-menu-pop").hidden && sceneOpen(), "Escape closes the menu first, not Scene");
      q("#scPhoto").click();   // (an empty scene: Photo asks for a Sim first, and isn't A Sim from a photo)
      await until(() => /Add a Sim or a piece of furniture first/.test(q("#toast")?.textContent || ""), "Photo's own message");
      ok(q("#scDialog").hidden, "no photo Sim box from the Photo button");
      q("#scFileMenu").click(); q("#scOpen").click();
      await until(() => !q("#scDialog").hidden, "Open or start a scene");
      ok(q("#scFileMenu + .sc-menu-pop").hidden, "a choice closes the menu");
      q("#scDialog [data-sc-dlg-close]").click();
      // (Part 7, 8.37 item 30) Dance from a video on an empty scene says what it does and asks for Sims first, with Add…
      q("#scCopy").click();
      await until(() => !q("#scDialog").hidden, "Dance from a video's box");
      ok(/Add the Sims who'll dance to the scene first/.test(q("#scDialog").textContent) && /camera follows the song's own shots/.test(q("#scDialog").textContent), "says what it does and what comes first");
      ok(q('#scDialog [data-sc-add="any"]'), "with Add…");
      q("#scDialog [data-sc-dlg-close]").click();
      // (0.75) the music video maker loads its own file when it's first opened; an empty scene asks for Sims first
      await StudioScene.musicVideo();
      await until(() => !q("#scDialog").hidden, "the one start screen for music videos (E32)");
      ok(/Add the Sims who'll dance to the scene first/.test(q("#scDialog").textContent), "asks for Sims first on an empty scene");
      q("#scDialog [data-sc-dlg-close]").click();
      ok(scripts().includes("/studio/musicvideo.js") && typeof StudioMusicVideo?.open === "function", "musicvideo.js loaded");
      ok(q("#scDialog").hidden, "no music video box for an empty scene");
      {   // (0.81) a long shot split into parts: each Sim carries on from where the last part left them; not across a cut
        const mv = (x, y) => ({motion: {x, y, lift: x.map(() => 0)}}), parts = {"0-2": mv([0, 800], [0, 0]), "1-2": {motion: {lift: [0, 0]}}, "0-0": mv([0, 500, 1000], [0, 0, 200]), "1-0": mv([0, 300], [0, -100]),
          "2-0": mv([0, 50], [0, 0]), "0-1": {absent: true}, "1-1": mv([0, 10], [0, 0])};
        const P = {parts: [[0, 24], [24, 40], [40, 50]], cuts: [40]}, carry = StudioMusicVideo.travelCarry(P, async (n, w) => parts[`${n}-${w}`]);
        eq(JSON.stringify(await carry(0, 0, parts["0-0"])), "[0,0]", "the first part starts where it is");
        eq(JSON.stringify(await carry(1, 0, parts["1-0"])), "[1000,200]", "the next part of the same shot carries on");
        eq(JSON.stringify(await carry(2, 0, parts["2-0"])), "[0,0]", "a part after a cut starts afresh");
        eq(JSON.stringify(await carry(1, 1, parts["1-1"])), "[0,0]", "someone not in the part before starts afresh");
        eq(JSON.stringify(await carry(1, 2, parts["1-2"])), "[800,0]", "a part copied without travel stays where the part before left them");
        // (1.02) and their facing carries on too, easing into the part's own over 1.5 s; not across a cut
        const tu = t => ({motion: {fps: 15, turn: t}}), tp = {"0-0": tu([0, 100, 6383]), "1-0": tu(Array(30).fill(500)), "2-0": tu([0, 0]), "1-1": tu([7, 7]), "1-3": {motion: {fps: 15, turn: Array(30).fill(500), cuts: [5]}}};
        const turns = StudioMusicVideo.turnCarry(P, async (n, w) => n === 0 && w === 1 ? {absent: true} : tp[`${n}-${w}`]);
        const t1 = await turns(1, 0, tp["1-0"]);
        eq(JSON.stringify([t1[0], t1[11], t1[22], t1[29]]), "[100,291,483,500]", "the facing carries on across a split, the short way round, then eases into its own");
        eq(await turns(2, 0, tp["2-0"]), null, "after a cut the facing is the part's own");
        eq(await turns(1, 1, tp["1-1"]), null, "someone not in the part before keeps their own facing");
        const tp3 = {...tp, "0-3": tp["0-0"]}, t3 = await StudioMusicVideo.turnCarry(P, async (n, w) => tp3[`${n}-${w}`])(1, 3, tp["1-3"]);
        eq(JSON.stringify([t3[0], t3[5], t3[6]]), "[100,500,500]", "the facing's ease ends at a cut inside the part");
        // the camera follows whoever stands tallest in the shot
        const mst = StudioMusicVideo.state, was = mst.p, det = sz => ({t: 0, box: [0, 0, 1, sz], hip: [0.5, 0.5], sz});
        mst.p = {shots: [{who: {0: {i: 0}, 1: {i: 1}, 2: {i: -1}}, people: [{dets: [det(0.3), det(0.4)]}, {dets: [det(0.8)]}]}, {who: {}, people: []}]};
        eq(StudioMusicVideo.leadOf(0), 1, "the close-up's performer leads");
        eq(StudioMusicVideo.leadOf(1), null, "nobody found: no lead");
        // (0.86) how tall someone stands: steady when they crouch, and points in black bars left out
        const H = 0.5, asp = 16 / 9, body = (hipY, crouch) => {
          const p = Array.from({length: 33}, () => [0.5, hipY]), at = (i, dx, y) => { p[i] = [0.5 + dx * H / asp, y]; };
          const sy = hipY - 0.302 * H, ny = sy - 0.106 * H;
          at(0, 0, ny); at(2, -0.03, ny - 0.02 * H); at(5, 0.03, ny - 0.02 * H); at(7, -0.04, ny); at(8, 0.04, ny);
          at(11, -0.0955, sy); at(12, 0.0955, sy); at(13, -0.1, sy + 0.153 * H); at(14, 0.1, sy + 0.153 * H);
          at(23, -0.05, hipY); at(24, 0.05, hipY);
          const ky = crouch ? hipY : hipY + 0.239 * H, kx = crouch ? 0.239 : 0.05, ay = ky + 0.239 * H;
          at(25, -kx, ky); at(26, kx, ky); at(27, -kx, ay); at(28, kx, ay); at(29, -kx, ay + 0.01 * H); at(30, kx, ay + 0.01 * H); at(31, -kx, ay + 0.02 * H); at(32, kx, ay + 0.02 * H);
          return p;
        };
        const up = StudioMusicVideo.stature(body(0.5, false), asp, [0, 0, 1, 1]), low = StudioMusicVideo.stature(body(0.7, true), asp, [0, 0, 1, 1]);
        ok(Math.abs(up / H - 1) < 0.1 && Math.abs(low / up - 1) < 0.1, `standing and crouching about as tall (${up.toFixed(3)}, ${low.toFixed(3)})`);
        const cut = body(0.5, false); for (const i of [25, 26, 27, 28, 29, 30, 31, 32]) cut[i] = [cut[i][0], 0.52];   // (legs squeezed up into the bar below 0.51)
        ok(Math.abs(StudioMusicVideo.stature(cut, asp, [0, 0, 1, 0.51]) / H - 1) < 0.15, "legs in the bars are left out");
        // (0.86) a group lined up as in the video: someone to the lead's right goes right; someone smaller, further back
        const flat = n2 => new Array(n2).fill(0), part = () => ({motion: {fps: 15, lift: flat(3), x: flat(3), y: flat(3)}, cam: {fps: 15, pitch: 0, yaw: flat(3), zoom: [1, 1, 1], px: flat(3), py: flat(3), lift: flat(3)}});
        const dq = (x, sz) => ({t: 0.05, box: [x - 0.05, 0.2, x + 0.05, 0.2 + sz], hip: [x, 0.5], sz});
        for (const [sz, want] of [[0.5, [-1511, 0]], [0.25, [-3022, -3387]]]) {
          mst.p = {vw: 16, vh: 9, parts: [[0, 0.2]], cast: [{}, {}], shots: [{t0: 0, t1: 0.2, who: {0: {i: 0}, 1: {i: 1}}, people: [{dets: [dq(0.5, 0.5)]}, {dets: [dq(0.75, sz)]}]}]};
          const ms = [part(), part()];
          StudioMusicVideo.lineUp(0, ms, () => ({x: 0, y: 0, turn: 0}), 3.3868);
          ok(Math.abs(ms[1].motion.x[0] - want[0]) < 2 && Math.abs(ms[1].motion.y[0] - want[1]) < 2 && ms[0].motion.x[0] === 0, `lined up (${Math.round(ms[1].motion.x[0])}, ${Math.round(ms[1].motion.y[0])}; want ${want})`);
        }
        mst.p = was;
        {   // (1.07) cross-fades between shots: half a second across a cut (less round a short shot), each side held outside its own shot
          const mst2 = StudioMusicVideo.state, was2 = mst2.p, fa = f => StudioMusicVideo.fadeAt(f / 30), r3 = x => Math.round(x * 1000) / 1000;
          mst2.p = {shots: [{t0: 0, t1: 2}, {t0: 2, t1: 2.3}, {t0: 2.3, t1: 10.01}, {t0: 10.01, t1: 20}]};
          eq(JSON.stringify([fa(55), fa(150), fa(292), fa(308), fa(599)]), "[null,null,null,null,null]", "no fade away from a cut");
          const x = fa(300), y = fa(301);
          eq(JSON.stringify([x.out, x.in, r3(x.a), r3(x.tOut * 30), r3(x.tIn * 30)]), "[2,3,0.48,300,301]", "before the cut: the shot going out moves on, the one coming in holds its first frame");
          eq(JSON.stringify([r3(y.a), r3(y.tOut * 30), r3(y.tIn * 30)]), "[0.547,300,301]", "after it: the shot going out holds its last frame");
          eq(JSON.stringify([fa(56).in, r3(fa(56).a), fa(64).in, fa(65).out, fa(73).in]), "[1,0.056,1,1,2]", "fades round a 0.3 s shot are 0.15 s each side and never meet");
          {   // (Phase 7) every frame of three minutes of shots, cuts off the frame grid and shots down to a tenth of a second
            const cuts = [0]; let sd = 11;
            while (cuts[cuts.length - 1] < 180) { sd = (sd * 16807) % 2147483647; cuts.push(cuts[cuts.length - 1] + (sd % 7 === 0 ? 0.1 + (sd % 40) / 100 : 0.6 + (sd % 9000) / 1000)); }
            const S3 = cuts.slice(0, -1).map((t0, i) => ({t0, t1: cuts[i + 1]}));
            mst2.p = {shots: S3};
            const N = Math.floor(S3[S3.length - 1].t1 * 30), bad = [], seen = {};
            let last = null;
            for (let f = 0; f < N; f++) {
              const g = fa(f), t = f / 30;
              if (!g) { last = null; continue; }
              const b = S3[g.in].t0, len = j => S3[j].t1 - S3[j].t0, h = Math.min(0.25, len(g.out) / 2, len(g.in) / 2);
              (seen[g.in] = seen[g.in] || []).push(f);
              if (g.in !== g.out + 1) bad.push(`${f}: shots ${g.out} and ${g.in}`);
              if (!(g.a > 0 && g.a < 1)) bad.push(`${f}: a ${g.a}`);
              if (Math.abs(t - b) >= h + 1e-9) bad.push(`${f}: ${r3(t - b)} s from its cut`);
              if (g.tOut >= b - 1e-9 || g.tOut < S3[g.out].t0 - 1e-9) bad.push(`${f}: going out drawn outside its shot`);
              if (g.tIn < b - 1e-9 || g.tIn >= S3[g.in].t1) bad.push(`${f}: coming in drawn outside its shot`);
              if (Math.abs(g.tOut - Math.min(t, g.tOut)) > 1e-9 || g.tOut > t + 1e-9 || (t < b && Math.abs(g.tOut - t) > 1e-9)) bad.push(`${f}: going out doesn't move on before its cut`);
              if (g.tIn < t - 1e-9 || (t >= b && Math.abs(g.tIn - t) > 1e-9 && Math.abs(g.tIn * 30 - Math.round(g.tIn * 30)) > 1e-6)) bad.push(`${f}: coming in isn't a frame of its own`);
              if (last && last.in === g.in && !(g.a > last.a)) bad.push(`${f}: a didn't rise`);
              last = g;
            }
            const joins = S3.length - 1, faded = Object.keys(seen).length, longest = Math.max(...Object.values(seen).map(v => v.length));
            ok(!bad.length && faded === joins && longest <= 15, `every frame of ${joins} joins (${faded} faded, at most ${longest} frames): ${bad.slice(0, 3).join("; ") || "fine"}`);
          }
          mst2.p = was2;
        }
        // (0.87) the song's beat: clicks at 128 a minute found within 15 ms; no clear beat gives nothing
        const rate = 11025, clk = new Float32Array(rate * 12);
        for (let t = 0.3; t < 12; t += 60 / 128) { const s0 = Math.round(t * rate); for (let k = 0; k < 300 && s0 + k < clk.length; k++) clk[s0 + k] += Math.exp(-k / 60) * Math.sin(k * 0.9); }
        const bt = StudioMusicVideo.beatsFrom(clk, rate);
        ok(bt && Math.abs(bt.bpm - 128) < 1 && bt.beats.slice(1, -1).every(b => { const ph = (b - 0.3) * 128 / 60; return Math.abs(ph - Math.round(ph)) * 60 / 128 < 0.02; }), `the beat of clicks (${bt?.bpm})`);
        let seed = 5; const hiss = Float32Array.from({length: rate * 12}, () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5);
        eq(StudioMusicVideo.beatsFrom(hiss, rate), null, "no beat in hiss");
        // (8.47) mouthing the words: a voice in the middle, on from 1 to 2 s and 3 to 4 s, over music that differs from side to side
        const vb = new AudioBuffer({length: 5 * 22050, numberOfChannels: 2, sampleRate: 22050}), vl = vb.getChannelData(0), vr = vb.getChannelData(1);
        for (let i = 0; i < vl.length; i++) {
          const s = i / 22050, sung = (s >= 1 && s < 2) || (s >= 3 && s < 4) ? 0.25 * Math.sin(2 * Math.PI * 440 * s) : 0, m = 0.1 * Math.sin(2 * Math.PI * 330 * s);
          vl[i] = sung + m; vr[i] = sung - m;
        }
        const sung = StudioMusicVideo.singTrack(vb), openAt = t => StudioMusicVideo.singAt(sung, t).open;
        ok(openAt(1.5) > 0.6 && openAt(3.5) > 0.6, "the mouth opens where someone sings");
        ok(openAt(0.6) < 0.1 && openAt(2.6) < 0.1 && openAt(4.6) < 0.1, "and not for the music alone");
        eq(StudioMusicVideo.singAt(sung, 6), null, "nothing past the song's end");
      }
      {
        // (0.87) Sims-style poses come to rest on the nearest beat or half beat, a third of a beat at most away
        const kt = StudioScene.kit;
        eq(JSON.stringify(kt.onBeat([0, 9, 17, 40, 59], [0, 12, 24, 36, 48], 60)), "[0,6,18,42,59]", "poses moved onto the beat");
        eq(JSON.stringify(kt.onBeat([0, 9, 59], null, 60)), "[0,9,59]", "no beat: left where they were");
        // (0.87) natural hands: a mix of the game's shapes near the person's, kept over a short gap, relaxed after a long one
        const G = kt.GAME_HANDS, rows = Array.from({length: 40}, (_, f) => ({l: G.fist, lSeen: f < 10 || (f >= 14 && f < 20)}));
        const nh = kt.naturalHands(rows), near = (h, g) => Math.abs(h.index[1] - g.index[1]) < 12;
        ok(near(nh[5].l, G.fist) && near(nh[12].l, G.fist), "a fist stays a fist over a short gap");
        ok(near(nh[39].l, G.relaxed), `a hand unseen for long eases to relaxed (${nh[39].l.index[1]})`);
        // (0.91) a copied dance's moves matched to the game's own: a move the game has is blended towards it (60%,
        // hands 30%); one nothing in the game is near is left alone
        {
          const names = ["spine0", "spine1", "spine2", "neck", "head", "l_clavicle", "r_clavicle", "l_upperarm", "r_upperarm", "l_forearm", "r_forearm", "l_hand", "r_hand"];
          const turned = [0, 0, Math.sin(20 * Math.PI / 180), Math.cos(20 * Math.PI / 180)], n = 12;
          const data = new Float32Array(n * names.length * 4); for (let i = 0; i < n * names.length; i++) data.set(turned, i * 4);
          const u8 = new Uint8Array(data.buffer); let bin = ""; for (const x of u8) bin += String.fromCharCode(x);
          const lib = kt.danceLibFrom({fps: kt.MOTION_FPS, bones: names, clips: [{key: "k", label: "Test", group: "Rave", frames: n, q: btoa(bin)}]});
          ok(lib && lib.clips[0].n === n, "the game's dances read");
          const base = {at: Object.fromEntries(names.map((nm, i) => [nm, i]))}, frames = () => Array.from({length: n}, () => ({sk: {q: names.map(() => [0, 0, 0, 1])}}));
          const angle = q => 2 * Math.acos(Math.min(1, Math.abs(q[3]))) * 180 / Math.PI;
          const near = frames(), got = kt.gameMoves(near, base, [0, 6, 11], lib, Array.from({length: n}, () => names.map(() => turned.slice())));
          ok(got && got.moves === 2 && Math.abs(angle(near[5].sk.q[7]) - 24) < 0.5 && Math.abs(angle(near[5].sk.q[11]) - 12) < 0.5, `a game move blended towards (${angle(near[5].sk.q[7]).toFixed(1)}, hand ${angle(near[5].sk.q[11]).toFixed(1)})`);
          const far = frames(); kt.gameMoves(far, base, [0, 6, 11], lib, Array.from({length: n}, () => names.map(() => [0, 0, 0, 1])));
          ok(angle(far[5].sk.q[7]) < 2, `a move the game hasn't got left alone (${angle(far[5].sk.q[7]).toFixed(1)})`);
          // (0.95) the game's moves mirrored: a dancer raising the right arm matches a game move raising the left
          const s15 = Math.sin(15 * Math.PI / 180), c15 = Math.cos(15 * Math.PI / 180), li = names.indexOf("l_upperarm"), ri = names.indexOf("r_upperarm");
          const one = new Float32Array(n * names.length * 4);
          for (let f = 0; f < n; f++) for (let b = 0; b < names.length; b++) one.set(b === li ? [0, 0, s15, c15] : [0, 0, 0, 1], (f * names.length + b) * 4);
          const u8b = new Uint8Array(one.buffer); let bin2 = ""; for (const x of u8b) bin2 += String.fromCharCode(x);
          const lib2 = kt.danceLibFrom({fps: kt.MOTION_FPS, bones: names, clips: [{key: "k", label: "Left", group: "Rave", frames: n, q: btoa(bin2)}]});
          const rest = {at: base.at, parent: names.map(() => -1), q: names.map(() => [0, 0, 0, 1]), t: names.map(() => [0, 0, 0])}, mine = names.map((nm, i) => i === ri ? [0, 0, -s15, c15] : [0, 0, 0, 1]);
          const right = frames(), got2 = kt.gameMoves(right, rest, [0, 6, 11], lib2, Array.from({length: n}, () => mine.map(q => q.slice())));
          ok(got2 && got2.mirrored === 2 && got2.blend > 0.5, `a game move mirrored to match (${got2 && got2.mirrored} of 2, blend ${got2 && got2.blend})`);
          // (1.00) a couple matched together: one dancing the slow dance's first half, the other its second, share it;
          // someone dancing their own move isn't pulled into a partner dance
          const li2 = names.indexOf("l_upperarm"), turn = (b, q) => names.map((_, i) => i === b ? q : [0, 0, 0, 1]);
          const qa = [0, 0, Math.sin(10 * Math.PI / 180), Math.cos(10 * Math.PI / 180)], qb = [Math.sin(10 * Math.PI / 180), 0, 0, Math.cos(10 * Math.PI / 180)], qo = [-Math.sin(Math.PI / 4), 0, 0, Math.cos(Math.PI / 4)];
          const clipOf = (key, label, group, pose) => { const f32 = new Float32Array(n * names.length * 4); for (let f = 0; f < n; f++) pose.forEach((q, b) => f32.set(q, (f * names.length + b) * 4)); const u = new Uint8Array(f32.buffer); let t = ""; for (const x of u) t += String.fromCharCode(x); return {key, label, group, frames: n, q: btoa(t)}; };
          const libP = kt.danceLibFrom({fps: kt.MOTION_FPS, bones: names, clips: [clipOf("a2a-slowdance-sima-loop1", "Slow dance (A)", "Partner dances", turn(li2, qa)),
            clipOf("a2a-slowdance-simb-loop1", "Slow dance (B)", "Partner dances", turn(ri, qb)), clipOf("rave", "Own move", "Rave", turn(ri, qo))]});
          const who = pose => ({lib: libP, base: {at: base.at}, before: Array.from({length: n}, () => pose.map(q => q.slice())), keys: [0, 6, 11]});
          const duo = kt.pairMoves(who(turn(li2, qa)), who(turn(ri, qb)));
          ok(duo && duo.used === 2 && duo.a[0].c === 0 && duo.b[0].c === 1 && duo.a[0].s === duo.b[0].s, `a couple shares the game's partner dance (${duo && duo.used} of ${duo && duo.of})`);
          const wk = (pose, keys) => ({...who(pose), keys}), mixed = kt.pairMoves(wk(turn(li2, qa), [0, 4, 8, 11]), wk(turn(ri, qb), [0, 2, 6, 10, 11]));
          eq(JSON.stringify(mixed && mixed.keys), "[0,4,8,11]", "two people's key poses merged, none closer than 3 frames, without thinning each other out");
          const solo = kt.pairMoves(who(turn(li2, qa)), who(turn(ri, qo)));
          ok(solo && solo.used === 0, `someone dancing their own move isn't paired (${solo && solo.used})`);
          const pl = frames(); kt.gameMoves(pl, base, [0, 11], libP, Array.from({length: n}, () => turn(ri, qb)), null, {keys: duo.keys, segs: duo.b});
          ok(angle(pl[5].sk.q[ri]) > 10, `the couple's moves are the ones danced (${angle(pl[5].sk.q[ri]).toFixed(1)})`);
          const tr = (x, k2) => ({aspect: 1, f: Array.from({length: 9}, () => ({img: Array.from({length: 33}, (_, i) => i === 11 || i === 12 ? [x, 0.3] : i === 23 || i === 24 ? [x, 0.5 + k2] : [x, 0.4])}))});
          ok(kt.closeTogether(tr(0.4, 0), tr(0.6, 0)) && !kt.closeTogether(tr(0.1, 0), tr(0.9, 0)), "people dancing together told from people apart");
        }
        // (0.90) Sims-style hands: a shape held a second at least, each change ramped rather than snapped
        const flick = Array.from({length: 60}, (_, f) => ({l: Math.floor(f / 4) % 2 ? G.open : G.fist})), gh = kt.gameHands(flick);
        const fistNow = gh.map(r => r.l.index[1] > 90), changes = fistNow.filter((x, f) => f && x !== fistNow[f - 1]).length;
        ok(changes <= 60 / (kt.MOTION_FPS * 1) + 1, `a hand flicking every 4 frames changes shape at most once a second (${changes})`);
        const step = kt.gameHands(Array.from({length: 40}, (_, f) => ({l: f < 20 ? G.fist : G.open}))).map(r => r.l.index[1]);
        ok(step.some(x => x > 5 && x < 93), `a change ramps through between (${step.slice(20, 26).map(Math.round)})`);
        // (0.87) a seated person's thighs, read sloping down, raised to level; a standing person left alone
        const M3 = kt.M, pose = (kneeFwd, kneeDown) => { const p = Array.from({length: 33}, () => [0, 0, 1]);
          for (const [sx, h, k, a, he, to] of [[-0.1, 23, 25, 27, 29, 31], [0.1, 24, 26, 28, 30, 32]]) { p[h] = [sx, 0, 0.5]; p[k] = [sx, kneeFwd, 0.5 - kneeDown]; p[a] = [sx, kneeFwd + 0.02, 0.07 - kneeDown + 0.19]; p[he] = [sx, kneeFwd - 0.02, 0.05 - kneeDown + 0.19]; p[to] = [sx, kneeFwd + 0.15, 0.05 - kneeDown + 0.19]; }
          return p; };
        const sat = Array.from({length: 24}, () => pose(0.28, 0.19)), w = M3.seatFix(sat);
        ok(w[12] > 0.9 && Math.abs(sat[12][25][2] - (0.5 - 0.338 * Math.sin(7 * Math.PI / 180))) < 0.01, `a seated person's thighs come up to 7 degrees below level (${sat[12][25][2].toFixed(3)})`);
        // (1074) and whatever the picture says of their legs, or with their feet out of it
        eq([0.3, 0.5, 0.56, 0.7, null].map(v => { const P = Array.from({length: 24}, () => pose(0.28, 0.19)); return M3.seatFix(P, M3.SIT_RUN, P.map(() => v))[12] > 0.9; }), [true, true, true, true, true], "the same sitter, by the picture's figure");
        const stood = Array.from({length: 12}, () => pose(0.02, 0.45)); M3.seatFix(stood);
        ok(Math.abs(stood[6][25][2] - 0.05) < 1e-9, "standing legs left alone");
        // (963) the same knees on someone whose legs show long in the picture are a dancer's, not a sitter's
        const legPic = (knee, ankle = 0.3, up = 0) => { const i = Array.from({length: 33}, () => [0.5, 0.3]); i[23] = i[24] = [0.5, 0.5 + up]; i[25] = i[26] = [0.5, 0.5 + up + knee]; i[27] = i[28] = [0.5, 0.5 + up + ankle]; return kt.legsSeen(i); };
        const bent = Array.from({length: 24}, () => pose(0.22, 0.26)), inChair = Array.from({length: 24}, () => pose(0.28, 0.19));
        M3.seatFix(bent, M3.SIT_RUN, bent.map(() => legPic(0.123))); M3.seatFix(inChair, M3.SIT_RUN, inChair.map(() => legPic(0.09)));
        eq([legPic(0.15), legPic(0.05, 0.1), legPic(0.03, 0.13)].map(v => +v.toFixed(2)), [1, 1, 0.3], "(984) a child's short legs read as a grown-up's do");
        ok(Math.abs(bent[12][25][2] - 0.24) < 1e-9 && inChair[12][25][2] > 0.44 && legPic(0.14, 0.6) === null, `a dancer with bent knees isn't sat down (${bent[12][25][2].toFixed(3)}, seated ${inChair[12][25][2].toFixed(3)})`);
        // (973) someone sitting, filmed from 30 degrees above: their thighs look long in the picture, but they're folded; the dancer isn't
        const tip = (P, a) => P.map(p => p && p.map(([x, y, z]) => [x, y * Math.cos(a) + z * Math.sin(a), z * Math.cos(a) - y * Math.sin(a)]));
        const above = tip(Array.from({length: 24}, () => pose(0.33, 0.04)), Math.PI / 6), long = above.map(() => 0.85);
        const wAbove = M3.seatFix(above, M3.SIT_RUN, long), wBent = M3.seatFix(Array.from({length: 24}, () => pose(0.24, 0.24)), M3.SIT_RUN, long);
        ok(wAbove[12] > 0.9 && wBent[12] === 0, `sitting, from above ${wAbove[12]}, dancing ${wBent[12]}`);
        // (1002) the dancer leaning forward 18 and 25 degrees for part of the clip, 18 for all of it, and a half squat held upright; someone
        // seated who leans forward for a while still sits
        const bowed = (P, a, on) => P.map((p, f) => on(f) ? p.map((v, i) => i < 23 ? [v[0], (v[2] - 0.5) * Math.sin(a), 0.5 + (v[2] - 0.5) * Math.cos(a)] : v) : p);
        const part = f => f >= 18 && f < 42, back = p => { for (const i of [27, 28, 29, 30, 31, 32]) p[i] = [p[i][0], p[i][1] - 0.16, p[i][2] + 0.02]; return p; };   // (her shins slope back 20 degrees)
        const of = (y, z, a, on) => { const P = bowed(Array.from({length: 60}, () => y < 0.3 ? back(pose(y, z)) : pose(y, z)), a * Math.PI / 180, on); return M3.seatFix(P, M3.SIT_RUN, P.map(() => 0.74)); };
        eq([[0.22, 0.26, 18, part], [0.22, 0.26, 25, part], [0.22, 0.26, 18, () => true], [0.29, 0.21, 0, part]].map(a => Math.max(...of(...a))), [0, 0, 0, 0], "a leaning dancer and a half squat aren't sat down");
        const legs18 = f => { const P = f(); return M3.seatFix(P, M3.SIT_RUN, P.map(() => 0.74)); };
        ok(M3.seatFix(bowed(Array.from({length: 60}, () => pose(0.33, 0.04)), Math.PI / 9, part), M3.SIT_RUN, sat.concat(sat, sat).slice(0, 60).map(() => 0.5))[30] > 0.9, "someone seated, leaning forward");
        // (1031) a lean from start to end, 25 and 30 degrees, her thighs 45 and 40 forward and shins sloping back 20; someone seated leaning forward
        // 20 degrees, from 35 above; from behind, and with the feet out of the picture, the shape decides
        const dancer = (deg, a) => { const y = 0.34 * Math.sin(deg * Math.PI / 180); const P = Array.from({length: 60}, () => { const p = pose(y, 0.34 * Math.cos(deg * Math.PI / 180)); for (const i of [27, 28, 29, 30, 31, 32]) p[i] = [p[i][0], p[i][1] - 0.1, p[i][2]]; return p; }); return bowed(P, a * Math.PI / 180, () => true); };
        eq([[45, 25], [40, 30]].map(a => Math.max(...legs18(() => dancer(...a)))), [0, 0], "a dancer leaning forward the whole clip long isn't sat down");
        ok(legs18(() => tip(bowed(Array.from({length: 60}, () => pose(0.33, 0.04)), Math.PI / 9, () => true), 35 * Math.PI / 180))[30] > 0.9, "someone seated, leaning forward, from above");
        const high = tip(Array.from({length: 24}, () => back(pose(0.33, 0.04))), 40 * Math.PI / 180);   // (feet tucked back: from here they read as behind the hips)
        ok(M3.seatFix(high, M3.SIT_RUN, high.map(() => 0.85))[12] > 0.9, "someone sitting with their feet tucked back, from high above");
        const none = P => P.map(() => null), chair = Array.from({length: 24}, () => pose(0.33, 0.04));
        eq([Math.max(...M3.seatFix(dancer(45, 0), M3.SIT_RUN, none(dancer(45, 0)))), M3.seatFix(chair.map(p => p.map(v => v.slice())), M3.SIT_RUN, none(chair))[12] > 0.9], [0, true], "the picture can't say: a dancer and a sitter");
        const fromBehind = (x, wide = 1) => { const i = Array.from({length: 33}, () => [0.5, 0.3]); i[11] = [0.5 + x, 0.3]; i[12] = [0.5 - x, 0.3]; i[23] = i[24] = [0.5, 0.5]; i[25] = i[26] = [0.5, 0.6]; i[27] = i[28] = [0.5, 0.8]; return kt.legsSeen(i, wide); };
        eq([fromBehind(0.06), fromBehind(-0.06), fromBehind(-0.01), fromBehind(-0.015), fromBehind(-0.015, 16 / 9)].map(v => String(+v.toFixed(2))), ["0.5", "NaN", "0.5", "0.5", "NaN"], "from the front, from behind, side on, and (1056) nearly side on in a square and a wide picture");
        const seenIn = aspect => { const i = Array.from({length: 33}, () => [0.5, 0.3]); i[11] = [0.485, 0.3]; i[12] = [0.515, 0.3]; i[23] = i[24] = [0.5, 0.5]; i[25] = i[26] = [0.5, 0.6]; i[27] = i[28] = [0.5, 0.8];
          return StudioScene.cleanTrack({aspect, cuts: new Set(), f: Array.from({length: 20}, () => ({img: i, w: pose(0.02, 0.4).map(p => [p[0], p[2], p[1], 1])}))}).legs[10]; };
        eq([seenIn(1), seenIn(16 / 9)].map(v => String(+v.toFixed(2))), ["0.5", "NaN"], "and a clip is read by its own shape");
        // (1032) cut off at the thighs, the knees guessed at: out of view; the foot in the picture, or a knee it's sure of: a leg
        const cutLeg = (ankle, v) => { const p = {img: Array.from({length: 33}, (_, i) => [0.5 + (i % 2 ? 0.05 : -0.05), i < 23 ? 0.4 : i < 25 ? 0.7 : i < 27 ? (0.7 + ankle) / 2 : ankle]), w: pose(0.02, 0.4).map((q2, i) => [q2[0], i < 23 ? -0.5 : 0, 0, i > 24 ? v : 1])};
          const ct = StudioScene.cleanTrack({aspect: 1.5, cuts: new Set(), f: Array.from({length: 20}, () => p)}); return [ct.sure[10], ct[10][27][3], ct[10][23][3]].map(x => +x.toFixed(2)); };
        eq([cutLeg(1.1, 0.2), cutLeg(0.95, 0.2), cutLeg(1.1, 0.8)], [[-1, -1, 1], [0.2, 0.2, 1], [0.8, 0.8, 1]], "legs past the picture's edge that the model can't see");
        // (1055) legs hard to see, as at a desk or with a coat over the knees: level thighs are someone seated. (1032) Sloping ones, only guessed at, aren't,
        // and nor are any out of view
        eq([0.9, 0.2, -1].map(v => { const P = chair.map(p => p.map(q2 => q2.slice())); return M3.seatFix(P, M3.SIT_RUN, P.map(() => 0.4), P.map(() => v))[12] > 0.9; }), [true, true, false], "level thighs, legs seen, guessed at and out of view");
        eq([0.9, 0.2].map(v => { const P = Array.from({length: 24}, () => pose(0.3, 0.14)); return M3.seatFix(P, M3.SIT_RUN, P.map(() => 0.4), P.map(() => v))[12] > 0.9; }), [true, false], "sloping thighs, legs seen and guessed at");
        // (1051 to 1056) the fixed set. Every case read wrongly now is named in sitting_known.json: a change to the rule may take some off, never add
        // one (1088: they were only counted, so one could be put right and another go wrong unseen).
        // The dancers left wrong hold one lean or squat, dead still, all through the clip, which reads as someone seated does; the
        // sitters left wrong have sloping thighs or a deep sofa and are never seen standing, mostly from behind
        const set = window.sittingSet(M3, window.sittingReal), known = window.sittingKnown;
        eq(Object.keys(set), Object.keys(known), "the groups");
        for (const k of Object.keys(known)) {
          const more = set[k].wrong.filter(name => { const m = /^(.*), (\d+) round, (-?\d+) up$/.exec(name); return !m || !known[k][m[1]]?.[m[2]]?.includes(+m[3]); });
          ok(!more.length, `${k}: ${more.length} newly read wrongly: ${more.slice(0, 12).join("; ")}`);
        }
        eq(["dancer, moving", "dancer, for a while", "dancer, in between, for a while", "sitter, in between, for a while", "real"].map(k => set[k].wrong.length), [0, 0, 0, 0, 0], "none wrong at all");
        // (1076) on the floor with the knees up, standing up before and after: nothing to raise, so not a point moves
        const upKnees = Array.from({length: 40}, () => { const p = pose(0.32, -0.27); for (const i of [27, 28, 29, 30, 31, 32]) p[i] = [p[i][0], 0.01, 0.51]; return p; }), wasUp = JSON.stringify(upKnees); M3.seatFix(upKnees, M3.SIT_RUN, upKnees.map(() => 0.1));
        ok(JSON.stringify(upKnees) === wasUp, "someone on the floor with their knees up is left as they are");
        const off = Object.entries(set.real.share).filter(([k, v]) => v > (/^sits and stands, from the front/.test(k) ? 12 : /^sits/.test(k) ? 5 : 0));
        eq([off, Object.keys(set.real.share).length], [[], 14], "the real clips, in percent of frames wrong");
        // (1051) someone cut off at the thighs whose guessed feet land in the picture: legs that jump about are out of view and their back stays
        // up; legs as badly seen that keep still (under a long skirt) are legs
        const cut51 = (jump, v, share = 1) => {
          const f = Array.from({length: 40}, (_, n) => { const by = n % 2 ? jump : 0, low = n < 40 * share ? v : 0.95; return {img: Array.from({length: 33}, (_, i) => [0.5 + (i % 2 ? 0.05 : -0.05) + (i > 24 ? by : 0), i < 23 ? 0.4 : i < 25 ? 0.7 : i < 27 ? 0.8 : 0.9]),
            w: pose(0.02, 0.4).map((p, i) => [p[0], i < 23 ? -0.4 : i < 25 ? 0 : 0.3, i < 23 ? -0.5 : 0, i > 24 ? low : 1])}; });
          const ct = StudioScene.cleanTrack({aspect: 1.5, cuts: new Set(), f}); return [ct.sure[20] < 0, !!ct.guessed?.[20], ct.sure[38] < 0];
        };
        eq([cut51(0.1, 0.2), cut51(0.01, 0.2), cut51(0.1, 0.95), cut51(0.1, 0.2, 0.3)], [[true, true, true], [false, false, false], [false, false, false], [false, false, false]], "jumping legs, still ones, sure ones, and a short spell of guessing");
        // (1079) one leg guessed at all through, as a far leg is side on: that one's out of view, and the other isn't, though its knee is a little unsure
        const farLeg = (() => { const f = Array.from({length: 40}, (_, n) => ({img: Array.from({length: 33}, (_, i) => [0.5 + (i % 2 ? 0.05 : -0.05) + (i > 24 && i % 2 && n % 2 ? 0.1 : 0), i < 23 ? 0.4 : i < 25 ? 0.7 : i < 27 ? 0.8 : 0.9]),
            w: pose(0.02, 0.4).map((p, i) => [p[0], i < 23 ? -0.4 : i < 25 ? 0 : 0.3, i < 23 ? -0.5 : 0, i > 24 ? i % 2 ? 0.2 : 0.7 : 1])}));
          const ct = StudioScene.cleanTrack({aspect: 1.5, cuts: new Set(), f}); return [ct[20][25][3] < 0, ct[20][26][3] < 0, !!ct.guessed]; })();
        eq(farLeg, [true, false, false], "one leg out of view, the other seen");
        const backUp = a => { const p = pose(0.02, 0.4); for (const i of [11, 12]) p[i] = [i === 11 ? -0.18 : 0.18, 0.5 * Math.sin(a * Math.PI / 180), 0.5 + 0.5 * Math.cos(a * Math.PI / 180)]; M3.steadyBack([p, null], [true, true]); return Math.round(Math.atan2(p[11][1], p[11][2] - 0.5) * 180 / Math.PI); };
        eq([50, -50, 15].map(backUp), [20, -20, 15], "a guessed back leans 20 degrees at most");
        // (964) with hands and face read too, the points keep all the clip's notes
        const noted = Object.assign(Array.from({length: 3}, () => pose(0.28, 0.19)), {cuts: new Set([1]), root: [[0, 0]], legs: [1.5, 1.5, 1.5], beats: [2]}), up = [0, -0.1, 0], look = noted.map(() => ({lPalm: [up, up], rPalm: [up, up], head: [0, 0, -1, 1, 0, 0]}));
        for (const step of ["palmFromHand", "headFromFace"]) { const got = kt[step](noted, look); ok(got !== noted && got.length === 3 && ["cuts", "root", "legs", "beats"].every(k => got[k] === noted[k]), step + " keeps the clip's notes"); }
        // (670) the helper's answer as a person: its hands, read every second frame, carried to the frame after and no further
        const seven = Array.from({length: 7}, (_, j) => ({w: j, img: [], root: [j, 0], ...(j === 0 || j === 4 ? {hands: {l: j}} : {})}));
        const hr = kt.helperTracks({fps: 30, still: true, people: [{who: null, frames: seven}]}, 7, 1 / 30, true)[0];
        eq(JSON.stringify(hr.hands.map(x => x && x.l)), "[0,0,null,null,4,4,null]", "the helper's hands on their own frames");
        eq(JSON.stringify([hr.f.map(p => p.w), hr.root[6]]), "[[0,1,2,3,4,5,6],[6,0]]", "and its body");
        // (28 Dec 2026) several people: each their own, one gone for a while with nothing in those frames, and a camera that turned isn't a still one
        const both = kt.helperTracks({fps: 30, still: false, people: [{who: 1, frames: seven}, {who: 4, frames: seven.map((x, j) => j < 5 ? x : null)}]}, 7, 1 / 30, true);
        eq(JSON.stringify(both.map(t => [t.pick, +t.seen.toFixed(2), t.stillCamera, t.f.map(p => p && p.id), t.root[5], t.hands[5]])), '[[1,1,false,[0,0,0,0,0,0,0],[5,0],{"l":4}],[4,0.71,false,[1,1,1,1,1,null,null],null,null]]', "two people");
        eq(kt.helperTracks({fps: 30, still: false, back: seven.map((_, j) => j), people: [{who: null, frames: seven}]}, 4, 2 / 30, true)[0].back, [0, 2, 4, 6], "the camera's turn, at Studio's own rate");
        // (650) a quick sit in the middle of standing: 0.8 s is one, 0.6 s isn't
        const quick = n => { const P = Array.from({length: 48}, (_, f) => f >= 18 && f < 18 + n ? pose(0.33, 0.07) : pose(0.02, 0.45)); return M3.seatFix(P)[18 + (n >> 1)] > 0.9; };
        eq([12, 9].map(quick), [true, false], "sitting down for 0.8 s, and for 0.6");
      }
      {
        // (0.87) the wrist eased: a bend past 40 degrees softened towards 70, a small one kept
        const M3 = StudioScene.kit.M;
        ok(typeof M3.easeWrist === "function", "the wrist easing is there");
      }
      // (0.79, 0.80) Add from Mod The Sims and What the tracker put in the game: their boxes open and close
      q("#scMoreMenu").click(); q("#scMts").click();
      await until(() => q("#scMtsUrl") && q("#scMtsRead"), "the Add from Mod The Sims box");
      ok(!q("#scMtsGo") && !q("#scMtsInstall"), "nothing to get ready before a page is read");
      q("#scDialog [data-sc-dlg-close]").click();
      // (Phase 5, P21) What the tracker put in the game is Tracker's changes: Scene steps aside for it, D brings it back
      q("#scMoreMenu").click();
      ok(/Tracker's changes/.test(q("#scMade").textContent), "More has Tracker's changes");
      q("#scMade").click();
      await until(() => !sceneOpen() && panel?.kind === "changes", "Tracker's changes, with Scene put away");
      closePanel(true);
      await Studio.scene({});
      await until(() => sceneOpen() && q("#scAnim"), "Scene again, as it was");
      q("#scAnim").click();
      await until(() => !q("#scTime").hidden, "the timeline");
      ok(q("#scTMore") && q("#scTLen") && q("#scTAlive") && q("#scTDrop"), "the timeline's More holds length, breathing and Remove");
      q("#scTMore").click();
      const len = q("#scTLen"); len.value = "8"; len.click(); len.dispatchEvent(new Event("change", {bubbles: true}));
      await until(() => StudioScene.state.scene.timeline?.len === 8, "the new length");
      ok(!q("#scTMore + .sc-menu-pop").hidden, "More stays open while its length is changed");
      q("#scCv").click();
      ok(q("#scTMore + .sc-menu-pop").hidden, "a click elsewhere closes it");
      StudioScene.state.rtab = "face"; q("#scTop [data-sc-tool=pose]").click();
      eq(StudioScene.state.rtab, "pose", "choosing Pose shows the Pose tab");
      q("#scTop [data-sc-tool=move]").click();
      q("#scAnim").click();
      await closeScene();
    });

    await check("Studio: a Sim from a photo: the dialog, slider names and the face model", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      q("#scAddAny").click();
      await until(() => q("#scAddPhoto"), "A Sim from a photo in Add…");
      q("#scAddPhoto").click();
      await until(() => q("#scPhFile") && q("#scPhSex"), "Choose a photo and Sex");
      ok(/The photos stay on this PC\. Untick it/.test(q("#scDialog").textContent), "says where the photos are kept, and how not to");
      eq(qa("#scPhSteps [data-ph-step]").map(b => b.textContent.replace(/^\d+\s*/, "")), ["Photo", "Face", "Hair and clothes", "Save", "In the game"], "the steps across the top (Part 7)");
      eq(q("#scPhSteps [aria-current=step]")?.dataset.phStep, "photo", "on the first step");
      ok(/Your photo shows here/.test(q("#scPhPhotoBox").textContent) && /Their Sim shows here/.test(q("#scPhSimBox").textContent), "the empty boxes say what shows there");
      ok(q("#scPhKeepRow").hidden && q("#scPhKeep").checked, "(8.41) Keep the photos: on, and shown once there's a photo");
      const tick = on => { q("#scPhKeep").checked = on; q("#scPhKeep").dispatchEvent(new Event("change", {bubbles: true})); };
      try { tick(false); eq(store.get("scPhKeep", true), false, "unticking it is remembered for the next Sim"); } finally { tick(true); }
      eq(store.get("scPhKeep", true), true, "and ticking it again");
      eq([...q("#scPhAge").options].map(o => o.value), ["Child", "Teen", "Adult", "Elder"], "Age offers the ages a photo can show");   // (0.67, B11)
      eq(q("#scPhAge").value, "Adult", "Age starts at Adult");
      eq([StudioScene.sliderLabel("uumodnosesmallbig"), StudioScene.sliderLabel("uumodchkbonesupdown"), StudioScene.sliderLabel("uumodmouthlipthickthinu")],
         ["Nose size", "Cheekbone height", "Upper lip fullness"], "slider names in words");
      // points turned, moved and made bigger are laid back where they were
      const R = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]], c = Math.cos(0.5), s = Math.sin(0.5);
      const Q = R.map(([x, y, z]) => [2 * (c * x - s * y) + 5, 2 * (s * x + c * y) - 3, 2 * z + 1]);
      const back = StudioScene.lay(Q, R);
      ok(back.every((p, k) => p.every((v, i) => Math.abs(v - R[k][i]) < 1e-6)), "laid back on the points they came from");
      eq([["Ann", "Ann"], ["A photo Sim", "Ann"], ["Bea", "Ann"]].map(([name, raw]) => StudioScene.kit.nameAfter({name, age: "Adult"}, raw)).concat(StudioScene.kit.nameAfter(null, "Ann")),
         [{name: "", age: "Adult"}, {name: "", age: "Adult"}, {name: "Bea", age: "Adult"}, null], "(1089) another photo: the last one's name goes, a typed one stays");
      const fm = await StudioScene.faceModel();
      ok(fm && typeof fm.detect === "function", "the face model is ready");
      fm.close();
      for (let k = errors.length - 1; k >= 0; k--) if (/TensorFlow Lite|XNNPACK|landmark_projection/.test(errors[k])) errors.splice(k, 1);
      q("#scDialog [data-sc-dlg-close]").click();
      await closeScene();
    });

    await check("Studio: photo Sims: a mark placed by hand, and the shadow under the eyes", async () => {   // (16 Dec 2026)
      const SS = StudioScene, b64of = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      // a flat square face across the whole picture, its texture laid on it the same way round: a click's place on
      // the picture is its place on the texture (mirrored, as the picture is shown as a camera in front sees it)
      const pos = new Float32Array(12), uv = new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), tri = new Uint16Array([0, 1, 2, 0, 2, 3]);
      const h = {sx: new Float32Array([0, 320, 320, 0]), sy: new Float32Array([0, 0, 320, 320]), sz: new Float32Array(4)};
      const view = {entry: {face: {pos: b64of(pos), uv: b64of(uv), tri: b64of(tri), n: 4}}, h, asSeen: true};
      const m = SS.handMarkAt(view, "mole", 0.25, 0.5, {face: 160, hex: "#402010", where: "left cheek"});
      eq([m.k, m.u, m.v, m.c, m.where], ["mole", 0.75, 0.5, "#402010", "left cheek"], "the mole where it was clicked, mirrored");
      ok(Math.abs(m.r - 0.022 * 160 / 2 / 320) < 1e-4 && m.e === 1, "its size a share of the face's height: " + m.r);
      const big = SS.handMarkAt(view, "mole", 0.25, 0.5, {face: 160, scale: 1.6});
      ok(Math.abs(big.r / m.r - 1.6) < 0.01, "Large is bigger");
      const scar = SS.handMarkAt(view, "scar", 0.5, 0.5, {face: 160});
      ok(scar.e >= 9.9 && Math.abs(scar.t) < 1e-3, "a scar long and thin, across the face");
      eq(SS.handMarkAt(view, "mole", 1.2, 0.5, {}), null, "nothing off the face");
      // the photo's colour under the eyes against the cheek's
      const cv = Object.assign(document.createElement("canvas"), {width: 400, height: 400}), g = cv.getContext("2d");
      const L = Array.from({length: 478}, (_, k) => ({x: 0.05 + (k % 22) * 0.04, y: 0.05 + Math.floor(k / 22) * 0.04}));
      const ring = (ids, x0, x1, y) => ids.forEach((k, i) => { L[k] = {x: x0 + (x1 - x0) * i / (ids.length - 1), y}; });
      ring([130, 25, 110, 24, 23, 22, 26, 112, 243], 0.30, 0.45, 0.40); ring([143, 111, 117, 118, 119, 120, 121, 128, 245], 0.30, 0.45, 0.47);
      ring([359, 255, 339, 254, 253, 252, 256, 341, 463], 0.70, 0.55, 0.40); ring([372, 340, 346, 347, 348, 349, 350, 357, 465], 0.70, 0.55, 0.47);
      L[205] = {x: 0.36, y: 0.6}; L[425] = {x: 0.64, y: 0.6}; L[1] = {x: 0.5, y: 0.52}; L[10] = {x: 0.5, y: 0.2}; L[152] = {x: 0.5, y: 0.8};
      g.fillStyle = "#c89878"; g.fillRect(0, 0, 400, 400);
      const same = SS.underEyeRead(cv, L);
      ok(same && Math.abs(same.dL) < 0.5 && same.ratio.every(r => Math.abs(r - 1) < 0.02), "the same skin: no darker under the eyes");
      g.fillStyle = "#8a6458"; g.fillRect(120, 160, 60, 28); g.fillRect(220, 160, 60, 28);
      const dark = SS.underEyeRead(cv, L);
      ok(dark.dL > 8 && dark.ratio.every(r => r < 0.8), "darker under the eyes, and by how much: " + JSON.stringify(dark));
      ok(SS.underEyeRead(Object.assign(document.createElement("canvas"), {width: 40, height: 40}), L) === null, "a face too small to read: none");
      // (8.89) every step of reading a photo's colours runs: a slip in one is caught there and only the console says so
      const read = await SS.photoColours(cv, L, null, {sex: "f", age: "Adult"});
      ok(read.raw.areas?.iris && read.raw.areas.sclera && [1, 2, 3, 4].includes(read.tone) && /^#[0-9a-f]{6}$/.test(read.codes?.hair || ""), "the skin, eyes and hair read area by area: " + JSON.stringify(read).slice(0, 300));
      // (1294) the whole face's rule itself, on numbers made from its own weights to give each answer
      const R = await (await fetch("/studio/photo_look.json")).json(), labs = {seg: [60, 12, 15], skin: [62, 12, 16], hair: [20, 2, 4]};
      const feats = (drawn, skin, hair) => {   // (the smallest numbers whose scores are the ones asked for)
        const rows = [], want = [], beside = (r, l) => l.flatMap(c => [c[0] / 50, c[1] / 20, c[2] / 20]).map(v => v * r.beside);
        for (const [r, add, scores] of [[R.drawn, [], [drawn]], [R.skin, beside(R.skin, [labs.seg, labs.skin]), skin], [R.hair, beside(R.hair, [labs.hair]), hair]])
          r.w.forEach((w, k) => { rows.push(w.slice(0, w.length - add.length)); want.push((scores[k] - r.b[k]) / r.scale - add.reduce((t, v, i) => t + v * w[w.length - add.length + i], 0)); });
        const A = rows.map((a, i) => [...rows.map(b => a.reduce((t, v, j) => t + v * b[j], 0)), want[i]]), n = A.length;
        for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (j !== i) { const k = A[j][i] / A[i][i]; for (let c = i; c <= n; c++) A[j][c] -= k * A[i][c]; }
        const f = rows[0].map((_, j) => rows.reduce((t, r, i) => t + r[j] * A[i][n] / A[i][i], 0));
        return [f, f];
      };
      const guess = async (drawn, skin, hair) => SS.wholeGuess(null, null, labs, feats(drawn, skin, hair)), sure = t => [1, 2, 3, 4].map(k => k === t ? 0.9 : 0.1), black = [0.8, 0.2, -0.2, -0.2];
      for (const t of [1, 2, 3, 4]) eq((await guess(-0.5, sure(t), black)).tone, t, "tone " + t);
      // (9.13) asked about where the pixels are two or more tones lighter, never once a tone's been chosen by hand, nor over a custom skin
      eq([[4, 1], [4, 2], [3, 1], [4, 3], [1, 4], [2, 2], [4, 0], [undefined, 1]].map(([w, p]) => SS.toneOther(w, p)), [1, 2, 1, 0, 0, 0, 0, 0], "which are asked about");
      { const ask = (chose, spec) => { const ph = {spec: {tone: 4, ...spec}, chose: new Set(chose)}; return [SS.toneAskFor(ph, {tone: 4, other: 1}), ph.toneAsk?.tone || 0, ph.spec.tone]; };
        eq([ask([], {}), ask(["tone"], {}), ask([], {skin: "x"}), ask([], {tone: 2})], [[true, 1, 4], [false, 0, 4], [false, 0, 4], [false, 0, 2]], "the whole face's stays until they choose"); }
      eq((await guess(-0.5, [0, 0.5, 0.05, 0.48], black)).tone, 3, "two tones that score nearly the same: the one between them");
      const hairs = [black, [0.2, 0.8, -0.2, -0.2], [0.1, 0.2, 0.9, -0.4], [0.1, 0.3, 0, 0.9]];
      eq((await Promise.all(hairs.map(h => guess(-0.5, sure(2), h)))).map(g => [g.dark, g.grey, g.light]), [["black", false, false], ["brown", false, false], ["brown", true, false], ["brown", false, true]], "black, brown, grey and light hair");
      eq([(await guess(-0.5, sure(2), [0.1, 0.5, 0.55, 0.5])).greyer, (await guess(-0.5, sure(2), [0.1, 0.5, 0.5, 0.55])).greyer], [true, false], "(1578) greyer than blond, for a Sim made an elder");
      eq([(await guess(-0.5, sure(2), [0.53, 0.5, 0, 0])).dark, (await guess(-0.5, sure(2), [0.58, 0.5, 0, 0])).dark], ["brown", "black"], "(1298) only just blacker than brown is brown");
      eq((await guess(-0.5, sure(2), [0.1, 0.5, 0.55, 0])).grey, false, "only just greyer than brown isn't grey");
      eq(await guess(0.4, sure(2), black), {drawn: true}, "a picture of a Sim is left to the pixels");
      // (1537) and on made-up numbers that owe nothing to its weights, the answers it gave when it was measured on the portraits (28 Dec
      // 2026): weights changed by accident give others. A new fit changes these on purpose, after the outside check is run again
      const noise = s => { let x = s * 7919; const f = Array.from({length: R.drawn.w[0].length}, () => { x = x * 16807 % 2147483647; return (x / 2147483647 - 0.5) * 0.6; }); return [f, f]; };
      const plain = async s => { const g = await SS.wholeGuess(null, null, labs, noise(s)); return g.drawn ? "drawn" : [g.tone, g.dark, g.grey && "grey", g.light && "light"].filter(Boolean).join(" "); };
      eq(await Promise.all([1, 3, 4, 7, 12, 43, 48, 58, 94].map(plain)), ["1 black light", "2 brown", "drawn", "1 brown", "4 black", "3 black grey", "1 brown light", "3 brown", "4 black grey"], "the rule as it was measured");
      // (1296) and what it can't judge is left to the pixels on purpose
      eq(await guess(-0.5, [-0.2, -0.25, -0.3, -0.5], black), {unsure: true}, "no tone fits");
      const good = feats(-0.5, sure(2), black), refused = async (f, l = labs) => { try { await SS.wholeGuess(null, null, l, f); return false; } catch (e) { return /aren't as the colour rule expects/.test(e.message); } };
      eq([await refused([good[0].slice(1)]), await refused([good[0].map((v, i) => i === 7 ? NaN : v)]), await refused([]), await refused(good, {...labs, seg: [NaN, 0, 0]}), await refused(good)], [true, true, true, true, false], "the wrong count, or not numbers");
      // (664) the colour a lipstick or facial hair needs for the photo's: the game's own come back as they are
      await SS.makeupTable();
      const lips = (await (await fetch("/studio/makeup.json")).json()).kinds.lipstick, red = lips.items.find(x => x.tex === "uuface-lip-classicred"), Ls = 64;
      const cu = {game: {lipstick: Object.fromEntries(lips.items.map((x, i) => [x.tex, {rgb: [60 + 6 * i % 140, 40 + 5 * i % 90, 40 + 7 * i % 100], alpha: 0.78}]))}};
      ok(/^#[0-9a-f]{6}$/.test(SS.lipColour({skin: [Ls, 0, 0], lips: red.seen["2"].map((v, i) => v + lips.bare.line[i][0] + lips.bare.line[i][1] * Ls)}, cu)), "a lip colour");
      eq(SS.lipColour({skin: [Ls, 0, 0], lips: null}, cu), null, "lips that can't be read: none");
      // (1316) red lips are given a lipstick, but not on skin the photo shows as pure white
      const redAt = L => SS.suggestLipstick({skin: [L, 0, 0], lips: red.seen["2"].map((v, i) => v + lips.bare.line[i][0] + lips.bare.line[i][1] * L)}, "f", "Adult");
      eq([!!redAt(Ls), !!redAt(88), redAt(92), redAt(100)], [true, true, null, null], "no lipstick from a photo that's far too bright");
      // (2428) never one from a pack this player's game hasn't got: the next nearest, or none
      const pink = lips.items.find(x => x.tex === "uufaceonlynewmakeup-lip-drenchedp");
      const lipsAs = (it, makeup) => SS.suggestLipstick({skin: [Ls, 0, 0], lips: it.seen["2"].map((v, i) => v + lips.bare.line[i][0] + lips.bare.line[i][1] * Ls)}, "f", "Adult", makeup && {game: {makeup}});
      const without = lips.items.map(x => x.tex).filter(t => !t.includes("onlynewmakeup"));
      eq([lipsAs(pink), lipsAs(pink, [pink.tex]), lipsAs(pink, [])], [pink.tex, pink.tex, pink.tex], "the nearest, when the game has it or nothing's known");
      eq(lipsAs(pink, without), "uuface-lip-dkpink", "the nearest the game has");
      eq([SS.beardColour({hairAt: {upper: [0.2, 0.1, 0], chin: [0.4, 0.3, 0.2], jaw: null}}, "uuface-goatee"), SS.beardColour({hairAt: {}}, "uuface-stubble1")], ["#4d331a", null], "facial hair's colour where that kind grows");
      // (2349) a black beard on dark skin stays black in the Sim's light, and grey on an elder; (2351) none seen is said, once
      {
        const rd = {rgb: "#241c19", skin: [0.42, 0.28, 0.21], parts: {}, maybe: {m: 0.8}}, sp = {sex: "m", tone: 4}, lum = h => Math.max(...[1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)));
        const got = ["Adult", "Elder"].map(age => SS.beardMadeRgb({fhRead: rd, age, spec: sp}, sp));
        ok(lum(got[0]) < 70 && lum(got[1]) > 95, "a made beard's colour: " + got);
        eq(SS.beardMadeRgb({fhRead: null, spec: sp}, sp), null, "not read: the older way");
        const says = (read, more = {}) => { const spec = {sex: "m", age: "Adult", ...more}; return /No facial hair seen/.test(SS.beardHtml({fhRead: read, age: "Adult", spec}, spec)); };
        eq([says(rd), says({...rd, parts: {m: 0.8}}), says(rd, {beard: "uuface-goatee"}), says(null), says(rd, {sex: "f"})], [true, false, false, false, false], "(2351) said only where the photo showed none and they have none");
        const c = document.createElement("canvas"), g = c.getContext("2d"), B = Array.from({length: 478}, () => ({x: 0.5, y: 0.5}));   // (brows with thin black hair on brown skin: the hair's colour, not half skin)
        c.width = c.height = 400; g.fillStyle = "rgb(120,80,60)"; g.fillRect(0, 0, 400, 400); g.fillStyle = "rgb(30,24,22)";
        B[33] = {x: 0.25, y: 0.5}; B[263] = {x: 0.75, y: 0.5};
        for (const [up, low, x0] of [[[107, 66, 105, 63, 70], [55, 65, 52, 53, 46], 0.42], [[336, 296, 334, 293, 300], [285, 295, 282, 283, 276], 0.58]])
          up.forEach((k, i) => { const x = x0 + (x0 < 0.5 ? -1 : 1) * 0.05 * i; B[k] = {x, y: 0.38}; B[low[i]] = {x, y: 0.42}; g.fillRect(400 * x - 12, 155, 24, 10); });
        const br = SS.browPatch(c, B);
        eq([br.rgb.map(v => Math.round(255 * v)), br.skin.map(v => Math.round(255 * v))], [[30, 24, 22], [120, 80, 60]], "a brow's hair, and the skin beside it");
      }
      // (P4) eyeshadow, eyeliner and blush read off a painted face; bare cheeks give no blush
      const Q = Array.from({length: 478}, () => ({x: 0.5, y: 0.5})), put = (ks, at) => ks.forEach((k, i) => { const [x, y] = at(i / Math.max(1, ks.length - 1)); Q[k] = {x, y}; });
      put([10, 152], t => [0.5, 0.1 + 0.8 * t]); put([151, 197], t => [0.5, 0.2 + 0.3 * t]); put([108, 337], t => [0.4 + 0.2 * t, 0.21]);
      for (const [lid, brow, cheek, m] of [[[33, 246, 161, 160, 159, 158, 157, 173, 133], [46, 53, 52, 65, 55], [50, 101, 118, 117, 123, 147, 187, 205], 0], [[263, 466, 388, 387, 386, 385, 384, 398, 362], [276, 283, 282, 295, 285], [280, 330, 347, 346, 352, 376, 411, 425], 1]]) {
        const sx = x => m ? 1 - x : x;
        put(lid, t => [sx(0.26 + 0.16 * t), 0.42]); put(brow, t => [sx(0.26 + 0.16 * t), 0.3]); put(cheek, t => [sx(0.3 + 0.05 * Math.cos(5.5 * t)), 0.62 + 0.05 * Math.sin(5.5 * t)]);
      }
      const madeUp = (lids, cheeks, line = "#1a1412") => {
        const c = Object.assign(document.createElement("canvas"), {width: 500, height: 500}), g = c.getContext("2d"), fill = (col, x, y, w, h) => { g.fillStyle = col; g.fillRect(500 * x, 500 * y, 500 * w, 500 * h); };
        fill("#d8a98c", 0, 0, 1, 1); for (const x of [0.25, 0.57]) { fill(lids, x, 0.3, 0.18, 0.11); fill(line, x, 0.41, 0.18, 0.02); } for (const x of [0.24, 0.64]) fill(cheeks, x, 0.56, 0.12, 0.12);
        return SS.eyeAndCheekColours(c, Q);
      };
      const rgb3 = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), azure = madeUp("#4f7fb8", "#d8a98c"), sooty = madeUp("#262324", "#d88078"), top = c => Math.max(...rgb3(c));
      ok(rgb3(azure.eyeshadow)[2] > rgb3(azure.eyeshadow)[0] + 60, "blue lids, a blue paint: " + azure.eyeshadow);
      eq(azure.blush, null, "bare cheeks: no blush to read");
      ok(top(sooty.eyeshadow) < 50 && Math.max(...rgb3(sooty.eyeshadow)) - Math.min(...rgb3(sooty.eyeshadow)) < 12, "black lids stay black, not blue: " + sooty.eyeshadow);
      ok(rgb3(sooty.blush)[0] > rgb3(sooty.blush)[1] + 60, "red cheeks, a red paint: " + sooty.blush);
      ok(top(sooty.eyeliner) < 50, "a dark line: " + sooty.eyeliner);
      // (P2) facial hair read off a painted face: none, a moustache alone, a full beard, a grey one on dark skin
      const FB = await SS.beardLooks(), F = Array.from({length: 478}, () => ({x: 0.5, y: 0.5}));
      for (const [k, [u, v]] of Object.entries(FB.points)) F[k] = {x: 1 - u, y: v};
      for (const [k, x, y] of [[4, 0.5, 0.56], [234, 0.09, 0.45], [454, 0.91, 0.45], [10, 0.5, 0.05], [152, 0.5, 0.9]]) F[k] = {x, y};
      const shaved = (skin, hair, boxes) => {
        const c = Object.assign(document.createElement("canvas"), {width: 600, height: 600}), g = c.getContext("2d"); g.fillStyle = skin; g.fillRect(0, 0, 600, 600);
        g.fillStyle = hair; for (const [x, y, w, h] of boxes) for (let q = 0; q < w * 600; q += 3) for (let r = 0; r < h * 600; r += 6) g.fillRect(x * 600 + q, y * 600 + r + q % 5, 2, 5);
        return SS.beardRead(c, F);
      };
      const lip = [[0.33, 0.605, 0.34, 0.06]], all = [...lip, [0.32, 0.66, 0.05, 0.16], [0.63, 0.66, 0.05, 0.16], [0.18, 0.78, 0.64, 0.13], [0.12, 0.66, 0.2, 0.16], [0.68, 0.66, 0.2, 0.16]];
      const none = await shaved("#d8a98c", "#d8a98c", []), tash = await shaved("#d8a98c", "#2a1a12", lip), full = await shaved("#d8a98c", "#2a1a12", all), dim = c => parseInt(c.slice(1, 3), 16);
      eq([Object.keys(none.parts), Object.keys(none.maybe).length > 0], [[], true], "a bare face stays bare, unless the player says otherwise");
      ok(tash.parts.m > 0.6 && !tash.parts.j && !tash.parts.k, "a moustache alone: " + JSON.stringify(tash.parts));
      ok(full.parts.m > 0.6 && full.parts.h > 0.6 && full.parts.j > 0.6 && full.parts.k, "a full beard: " + JSON.stringify(full.parts)); ok(dim(full.rgb) < 130, "in its colour: " + full.rgb);
      eq([{m: 1}, {m: 0.9, h: 0.8}, {m: 1, h: 1, j: 0.9}, {m: 0.3, h: 0.3, j: 0.3}, {m: 0.55, h: 0.55, j: 0.55}, {}].map(SS.gameBeard), ["uuface-mustache", "uuface-goatee", "uuface-beard", "uuface-stubble1", "uuface-stubble3", ""], "the nearest of the game's");
      const greyed = SS.beardGreyed("#2a1a12"), tones = [1, 3, 5].map(i => parseInt(greyed.slice(i, i + 2), 16));
      ok(Math.min(...tones) > 85 && Math.max(...tones) - Math.min(...tones) < 25, "(2340) an elder's dark beard is greyed: " + greyed);
      eq(SS.beardGreyed("#b8b4ae"), "#b8b4ae", "one that's grey already stays");
      // (P3) glasses: the frame's colour off a painted face, and the nearest of the game's at each age and sex
      const specs = rim => {
        const c = Object.assign(document.createElement("canvas"), {width: 500, height: 500}), g = c.getContext("2d"); g.fillStyle = "#d8a98c"; g.fillRect(0, 0, 500, 500);
        if (rim) { g.strokeStyle = rim; g.lineWidth = 5; for (const x of [170, 330]) { g.beginPath(); g.arc(x, 215, 52, 0, 7); g.stroke(); } g.beginPath(); g.moveTo(222, 205); g.lineTo(278, 205); g.moveTo(118, 210); g.lineTo(60, 210); g.moveTo(382, 210); g.lineTo(440, 210); g.stroke(); }
        return SS.frameColour(c, Q);
      };
      Q[133] = {x: 0.42, y: 0.42}; Q[362] = {x: 0.58, y: 0.42};
      const teal = specs("#1f6f6a"), soot = specs("#1c1a1a");
      ok(teal && teal[1] < -8, "a teal frame reads as teal: " + teal); ok(soot && soot[0] < 25 && Math.hypot(soot[1], soot[2]) < 8, "a black one as black: " + soot); eq(specs(null), null, "no rims, no colour");
      await SS.accTable();
      const near = (shape, frame, at, kind = "glasses") => SS.glassesNearest({kind, frame, near: kind === "sun" ? {["f|" + shape]: 1, ["m|" + shape]: 1} : {noframe: 0, thickrims: 0, thinframe: 0, thinrims: 0, [shape]: 1}}, at);
      eq([near("thinrims", null, "3m"), near("noframe", [20, 0, 0], "3f"), near("noframe", [35, 15, 20], "3f"), near("thickrims", null, "1f")],
         ["eyeglassesthinrims", "eyeglassesnoframe_black", "eyeglassesnoframe_tortoiseshell", "eyeglassesthickrims"], "the shape, in the colour nearest the photo's");
      ok(/^sunglassesdesigner_frame_pink/.test(near("designer", [60, 45, -5], "3f", "sun")), "sunglasses too");
      ok(!!SS.glassesNearest({kind: "glasses"}, "3f"), "a plain pair without the model");
      // P8: the outline of a drawn pair of round glasses found, a little to one side and tilted; and stretched by a slider
      {
        const cv = document.createElement("canvas"), g = cv.getContext("2d"), W = cv.width = 600, H = cv.height = 500, d = 200, an = 0.1, L = [], at = (x, y) => [300 + d * (x * Math.cos(an) - y * Math.sin(an)), 240 + d * (x * Math.sin(an) + y * Math.cos(an))];
        for (const [k, x, y] of [[33, -0.5, 0], [263, 0.5, 0], [133, -0.18, 0], [362, 0.18, 0], [168, 0, -0.05]]) { const [X, Y] = at(x, y); L[k] = {x: X / W, y: Y / H}; }
        g.fillStyle = "#d8a583"; g.fillRect(0, 0, W, H); g.strokeStyle = "#1a1a1a"; g.lineWidth = 0.04 * d;
        for (const s of [1, -1]) { g.beginPath(); g.arc(...at(s * 0.38, 0.05), 0.27 * d, 0, 7); g.stroke(); }
        const l = SS.lensGuess(cv, L);
        ok(l.r.length === 16 && l.r.every(r => Math.abs(r - 0.25) < 0.02) && Math.abs(l.gap - 0.76) < 0.02 && Math.abs(l.drop - 0.05) < 0.02 && Math.abs(l.rim - 0.04) < 0.015, "the drawn lenses: " + JSON.stringify(l));
        const ph = {spec: {lens: l}}, wide = v => Math.max(...v.map((r, k) => r * Math.cos(Math.PI * k / 8))) - Math.min(...v.map((r, k) => r * Math.cos(Math.PI * k / 8)));
        ok(SS.lensSlide(ph, {id: "scPhLens-w", value: "50"}) && Math.abs(wide(ph.spec.lens.r) - 0.6) < 0.02 && Math.abs(ph.spec.lens.r[4] - l.r[4]) < 0.02, "wider, and no taller: " + JSON.stringify(ph.spec.lens));
        ok(SS.lensSlide(ph, {id: "scPhLens-rim", value: "100"}) && ph.spec.lens.rim === 0.09 && !SS.lensSlide(ph, {id: "scPhAcc-glasses", value: "x"}), "a thicker frame");
        const seen = SS.lensFind({src: cv, L, glasses: "glasses"}), none = {src: cv, L, glasses: ""}, plain = SS.lensFind(none);
        ok(Math.abs(seen.gap - 0.76) < 0.02 && seen.rim >= 0.015, "found where the photo's glasses are");
        ok(none.lensPlain && plain.gap === 0.74 && plain.rim === 0.02, "(2346) a plain outline when none were seen: " + JSON.stringify(plain));
        const again = SS.lensFind(none, true);
        ok(!none.lensPlain && Math.abs(again.gap - 0.76) < 0.02, "and looked for when asked");
        const back = {src: cv, L}, tick = {id: "scPhLens", checked: true}, afresh = SS.lensFind(back);
        ok(!back.lensPlain && Math.abs(afresh.gap - 0.76) < 0.02, "(2350) not looked at yet isn't none seen");
        eq([SS.lensChange({src: cv, L, spec: {}}, tick), SS.lensChange({src: cv, L, glasses: null, spec: {}}, tick)], ["look", "all"], "(2350) a saved one's photo is looked at first");
      }
      // P9: a solid beard's outline by its sliders, held to what the game's can take; only one well below the chin is worn unasked
      {
        const ph = {spec: {solid: {tip: 1.8, w: [1.5, 1.4, 1, 0.5]}}};
        ok(SS.solidSlide(ph, {id: "scPhSolid-tip", value: "100"}) && ph.spec.solid.tip === 2.5 && SS.solidSlide(ph, {id: "scPhSolid-2", value: "0"}) && ph.spec.solid.w.join() === "1.5,1.4,0.15,0.5", "longer, and narrow low down: " + JSON.stringify(ph.spec.solid));
        ok(!SS.solidSlide(ph, {id: "scPhSolid-9", value: "5"}) && !SS.solidSlide({spec: {}}, {id: "scPhSolid-tip", value: "5"}), "nothing else is one of its sliders");
        const L = []; L[33] = {x: 0.4}; L[263] = {x: 0.6}; L[168] = {x: 0.5};
        const like = (long, seen = true) => SS.solidWanted({L, solidOf: L, solidRead: {long, seen}});
        eq([like(0.7), like(0.2), like(0.7, false), SS.solidWanted({L})], [true, false, false, false], "a long beard only, and one that's all in the photo");
        const offered = (parts, sp = {}, long = 0.7) => { const spec = {sex: "m", ...sp}; return !!SS.solidOffer({L, spec, age: "Elder", solidOf: L, solidRead: {long, seen: true}, fhRead: {parts}}, spec); };
        eq([offered({}), offered({m: 0.5}, {fhair: {m: 0.5}, beard: "uuface-mustache"}), offered({j: 0.9}), offered({}, {solid: {}}), offered({}, {beard: "uuface-beard"}), offered({}, {sex: "f"}), offered({}, {}, 0.2)],
           [true, true, false, false, false, false, false], "(2344) offered where only the outline shows it");
        eq([{sex: "m", beard: "uuface-beard"}, {sex: "m", cmk: {stubble: "x"}}, {sex: "m"}, {sex: "f", beard: "x"}, null].map(SS.beardWorn), [true, true, false, false, false], "(2347) whose facial hair a teen goes in without");
      }
      // (P5) earrings: the game's nearest, or nothing; a stud's own colour, never the hair's
      const ear = (kind, metal, at, lab = null, set = "gold") => SS.earringsNearest({kind, metal, set, lab}, at);
      eq([ear("stud", "gold", "3m"), ear("stud", "colour", "1f", [35, 30, -35], "silver"), ear("stud", "colour", "3f"), ear("large", "silver", "3f"), ear("large", "silver", "3m"), ear("small", "gold", "4m"), ear("drop", "silver", "3f"), ear("drop", "gold", "3m")],
         ["earringballstud_gold", "earringgemstud_silver_purple", "earringgemstud_gold_clear", "earringhooplarge_silver", "earringhoopsmall_silver", "earringhoopsmall_gold", "earringshell_creamsalmon", null], "the game's nearest earrings");
      eq([SS.earringsNearest(null, "3f"), SS.earringsNearest({sure: -4}, "3f")], [null, null], "none made out, none worn");
      const lobe = gem => { const cv = document.createElement("canvas"); cv.width = cv.height = 448; const g = cv.getContext("2d"); g.fillStyle = "#d9a68c"; g.fillRect(0, 0, 448, 448); g.fillStyle = "#b02a1c"; g.fillRect(330, 0, 118, 448); if (gem) { g.fillStyle = gem; g.beginPath(); g.arc(210, 230, 22, 0, 7); g.fill(); } return SS.earColour({lobe: cv}, false); };
      const green = lobe("#1f7a46");
      ok(green && green[1] < -20, "a green stone is green, beside red hair: " + green); eq([lobe("#151212"), lobe(null)], [null, null], "a black one and bare lobes take no colour from the hair");
      const wide = document.createElement("canvas"); wide.width = 400; wide.height = 400;
      const face = turn => { const P = []; for (const [k, x, y] of [[10, 200, 80], [152, 200, 320], [234, 110, 200], [454, 290, 200], [1, turn, 220]]) P[k] = {x: x / 400, y: y / 400}; return SS.earCuts(wide, P, 400, 400).map(c => c.side); };
      eq([face(200), face(140), face(270)], [[0, 1], [1], [0]], "an ear turned away isn't looked at");
      // laid on the head: one patch under each eye, between the rings, with the colour and strength asked for
      const P = L.map(p => [p.x * 512, p.y * 512, 0]), map = {L: P, vert: Int32Array.from(P, (_, k) => k), uv: Float32Array.from(P.flatMap(p => [p[0] / 512, p[1] / 512]))};
      const ue = SS.underEyeMarks(map, [120, 80, 70], 0.55, "under the eyes");
      eq(ue.map(x => [x.k, x.c, x.a, x.where]), [["undereye", "#785046", 0.55, "under the eyes"], ["undereye", "#785046", 0.55, "under the eyes"]], "two, as asked");
      ok(Math.abs(ue[0].u - 0.375) < 0.02 && Math.abs(ue[1].u - 0.625) < 0.02 && ue.every(x => Math.abs(x.v - 0.435) < 0.02), "each under its eye: " + ue.map(x => [x.u, x.v]).join(" "));
      ok(ue.every(x => x.e > 1.2), "wider than tall");
      // (2396) the game's heads take both eyes' lid edges from one half of the texture (the second went across the nose): those points are left out, and both patches stay put
      const lids = map.uv.slice(); for (const k of [359, 255, 339, 254, 253, 252, 256, 341, 463]) lids[2 * k] = 1 - lids[2 * k];
      const kept2396 = SS.underEyeMarks({...map, uv: lids}, [120, 80, 70], 0.55, "under the eyes");
      ok(kept2396.length === 2 && kept2396.every((x, n) => Math.abs(x.u - ue[n].u) < 0.03 && Math.abs(x.v - ue[n].v) < 0.03), "with the lid edges on one half: " + kept2396.map(x => [x.u, x.v]).join(" "));
    });

    await check("Studio: Try on lists clothes and hair, and says why when it can't", async () => {
      await Studio.scene({guids: [sim("Arthur").guid]});
      await until(() => sceneOpen() && StudioScene.state.scene.sims.length === 1, "Arthur in the scene");
      StudioScene.wardrobeDialog(0);
      await until(() => q("[data-ward-kind=top]") && q("[data-ward-kind=hair]") && q("#scWardCC"), "Tops, Hair and Only custom content");
      eq(qa("[data-ward-kind]").map(b => b.textContent), ["Tops", "Bottoms", "Full outfits", "Hair"], "a top and a bottom are listed apart (O1)");
      await until(() => /Couldn.t list them|Wear|Nothing matches|No custom|There are no/.test(q("#scWardList").textContent), "a list or why not", 15000);
      q("[data-ward-kind=hair]").click();
      await until(() => q("[data-ward-kind=hair]").classList.contains("on"), "Hair chosen");
      // (819) a picture beside each piece of clothing, asked for as it's shown and once only; none beside hair
      const PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", was = window.fetch, asked = [];
      const say = o => Promise.resolve(new Response(JSON.stringify(o), {status: 200, headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o) => {
        const m = String(u);
        if (m.includes("/api/studio/wardrobe/pic.json")) { const k = new URL(m, location.href).searchParams.get("key"); if (k.startsWith("0000000a")) asked.push(k); if (k === "0000000a:00000003" && asked.filter(x => x === k).length === 1) return say({error: "The game's 3D files aren't read yet."}); return say({png: k.endsWith("2") ? "" : PNG}); }
        if (m.includes("/api/studio/wardrobe.json")) return lists++, say({items: m.includes("kind=hair") ? [["0000000a:00000009", "afhairbob_red", ""]] : m.includes("kind=bottom") ? [["0000000a:00000003", "ambottomjeans_blue", "", 16, 7], ...copied]
          : [["0000000a:00000001", "amtopshirt_red", "", 4, 7], ["0000000a:00000002", "amtopshirt_odd", "", 4, 7]]});
        return was(u, o);
      };
      const host = document.createElement("div");
      let copied = [], lists = 0;
      document.body.append(host);
      try {
        StudioScene.wardrobePanel(host, {age: "Pictured", sex: "m", kinds: ["top", "bottom", "hair"], own: "Their own", wears: () => false, wear: () => ({}), body: () => null, put: async () => {}});
        const imgs = () => [...host.querySelectorAll("#scWardList img")];
        host.querySelector("[data-ward-kind=top]").click();
        await until(() => asked.length === 2 && imgs()[0]?.src === PNG, "the tops' pictures");
        eq(imgs().map(i => [i.dataset.wardPic, i.hasAttribute("src"), i.alt]), [["0000000a:00000001", true, ""], ["0000000a:00000002", false, ""]], "one that can't be drawn stays empty");
        host.querySelector("[data-ward-kind=bottom]").click();
        await until(() => imgs().length === 1 && imgs()[0].src === PNG, "the bottom's picture");
        host.querySelector("[data-ward-kind=top]").click();
        await until(() => imgs().length === 2, "the tops again");
        eq([imgs()[0].src === PNG, asked.length], [true, 4], "kept, not asked for again (988: only the bottom, whose first answer was an error)");
        eq([0, 1, 5, 50].map(n => Math.round(StudioScene.kit.wardWait(n))), [3, 5, 31, 60], "(1010) asked again later and later, up to a minute");
        host.querySelector("[data-ward-kind=hair]").click();
        await until(() => /red/.test(host.querySelector("#scWardList").textContent) && !imgs().length, "hair, with no pictures");
        // (1150) back in this window after a file was copied into Downloads: the lists asked for again, and the one that's open drawn again only if it's different
        host.querySelector("[data-ward-kind=bottom]").click(); await until(() => imgs().length === 1, "the bottoms");
        const row = host.querySelector("#scWardList .sc-sndrow"), before = lists; window.dispatchEvent(new Event("focus")); await until(() => lists > before, "asked again"); await sleep(60);
        ok(host.querySelector("#scWardList .sc-sndrow") === row, "nothing new, so nothing drawn again");
        copied = [["0000000b:00000004", "ambottomkilt_red", "Kilt.package", 16, 7]]; window.dispatchEvent(new Event("focus"));
        await until(() => /Kilt\.package/.test(host.querySelector("#scWardList").textContent), "the new bottom, with no reload");
      } finally { window.fetch = was; host.remove(); }
      q("#scDialog [data-sc-dlg-close]").click();
      await closeScene();
    });

    await check("Studio: a top and a bottom are chosen apart", async () => {
      const W = StudioScene.wornWith, sorted = o => Object.fromEntries(Object.entries(o).sort());
      const top = ["t:1", "aftopshirt_red", "", 4, 7], swim = ["t:2", "aftopbikini_red", "", 4, 8], tee = ["t:3", "aftoptee_blue", "", 4, 7], tops = [top, swim, tee];
      const jeans = ["b:1", "afbottomjeans_blue", "", 16, 7], skirt = ["b:2", "afbottomskirt_red", "", 16, 7], bottoms = [jeans, skirt], full = ["f:1", "afbodydress_red", "", 8, 7];
      const own = {keys: ["t:1", "b:1"], part: 4, own_bottom: true}, picked = {...own, own_bottom: false}, dressed = {keys: ["f:1", ""], part: 8};
      eq(W({}, "top", tee, own, tops, bottoms).wear, {outfit: "t:3", oname: tee[1], bottom: "b:1", bname: jeans[1]}, "a new top keeps their own bottom");
      eq(W({}, "top", swim, own, tops, bottoms).wear, {outfit: "t:2", oname: swim[1]}, "but not everyday trousers with a swimming top");
      eq(W({}, "top", tee, picked, tops, bottoms).wear, {outfit: "t:3", oname: tee[1]}, "a bottom that was only picked is picked again");
      eq(sorted(W({outfit: "t:1", bottom: "b:2", bname: skirt[1], hair: "h:1"}, "top", tee, own, tops, bottoms).wear), {bname: skirt[1], bottom: "b:2", hair: "h:1", oname: tee[1], outfit: "t:3"}, "and the one chosen stays");
      eq(W({}, "bottom", skirt, own, tops, bottoms), {wear: {outfit: "t:1", oname: top[1], bottom: "b:2", bname: skirt[1]}, picked: false}, "a new bottom keeps the top they have on");
      eq(W({}, "bottom", skirt, {keys: ["t:9", "b:1"], part: 4, own_bottom: true, outfit: "aftopnaked_darkred"}, tops, bottoms).wear, {outfit: "t:9", oname: "aftopnaked_darkred", bottom: "b:2", bname: skirt[1]}, "also one Create-a-Sim doesn't list");
      eq(W({outfit: "f:1"}, "bottom", jeans, dressed, tops, bottoms), {wear: {outfit: "t:3", oname: tee[1], bottom: "b:1", bname: jeans[1]}, picked: true}, "from a full outfit: a top in its colour");
      eq(W({outfit: "t:1", bottom: "b:2", bname: "x"}, "bottom", null, own, tops, bottoms).wear, {outfit: "t:1", oname: top[1]}, "Picked to go with the top");
      eq(W({outfit: "t:1", bottom: "b:2", bname: "x"}, "full", full, own, tops, bottoms).wear, {outfit: "f:1", oname: full[1]}, "a full outfit takes the bottom's place");
      eq(W({}, "bottom", jeans, dressed, [], bottoms), null, "no top to go with it");
    });

    await check("1096: a photo Sim's clothes are listed by what they're worn for", async () => {
      const gown = ["w:1", "afbodygown_red", "", 8, 32], both = ["w:2", "afbodyboth_red", "", 8, 33], day = ["w:3", "aftopshirt_red", "", 4, 7], coat = ["w:4", "aftopcoat_red", "", 4, 4096], dive = ["w:5", "aftopdive_red", "", 4, 8 | 512];
      const jeans = ["w:6", "afbottomjeans_red", "", 16, 7], ski = ["w:7", "afbottomski_red", "", 16, 4096 | 1], other = ["w:8", "afbottomother_red", "x.package", 16, 2], real = window.fetch, host = document.createElement("div");
      window.fetch = (u, o) => String(u).includes("/api/studio/wardrobe") ? Promise.resolve(new Response(JSON.stringify(String(u).includes("/pic.json") ? {error: "none"} : {items: String(u).includes("kind=bottom") ? [jeans, other, ski] : [gown, both, day, coat, dive]}),
        {status: 200, headers: {"Content-Type": "application/json"}})) : real(u, o);
      document.body.append(host);
      let on = {outfit: "w:3", oname: day[1], bottom: "w:6", bname: jeans[1]}, body = {keys: ["w:3", "w:6"], part: 4, own_bottom: false, cats: 7};
      const keys = () => [...host.querySelectorAll("#scWardList [data-ward-wear]")].map(b => b.dataset.wardWear).filter(Boolean).join(" ");
      const list = async (kind, wear, want) => {
        const w = host.querySelector("#scWardWear"); w.value = wear; w.dispatchEvent(new Event("change"));
        host.querySelector(`[data-ward-kind=${kind}]`).click();
        await until(() => keys() === want, `${kind}, ${wear}: ${want || "none"} (${keys()})`);
      };
      const wear = async key => { let put = null; on.done = w => { put = w; }; host.querySelector(`[data-ward-wear="${key}"]`).click(); await until(() => put && !host.dataset.wearing, "put on"); return put; };
      try {
        StudioScene.wardrobePanel(host, {age: "Worn for", sex: "f", kinds: ["top", "bottom", "full"], byWear: "everyday", own: "The game's choice", wears: () => true,
          wear: () => ({outfit: on.outfit, oname: on.oname, bottom: on.bottom, bname: on.bname}), body: () => body, put: async w => on.done(w)});
        await list("full", "everyday", "w:2"); await list("full", "formal", "w:1"); await list("top", "swimwear", "w:5"); await list("top", "formal", "");
        ok(/No tops for formal wear at this age and sex\. Look in Full outfits\./.test(host.querySelector("#scWardList").textContent), "said where there are none");
        eq([...host.querySelector("#scWardWear").options].filter(x => !x.hidden).map(x => x.value), ["everyday", "formal", "swimwear", "outerwear"], "only the kinds there's something for");
        await list("bottom", "swimwear", "");
        const w = host.querySelector("#scWardWear"); w.value = "formal"; w.dispatchEvent(new Event("change"));
        await until(() => keys() === "w:1" && host.querySelector("[data-ward-kind=full]").classList.contains("on"), "straight to Full outfits where that's all there is");
        eq(host.querySelector('[data-ward-wear="w:1"]').textContent, "Wear", "not on yet");
        on = {outfit: "x:1", oname: gown[1]}; body = {keys: ["x:1", ""], part: 8, cats: 32};
        await list("bottom", "everyday", "w:6 w:8 w:7"); await list("full", "formal", "w:1");
        eq(host.querySelector('[data-ward-wear="w:1"]').textContent, "Wearing", "1133: another pack's copy of the same clothes");
        on = {outfit: "w:3", oname: day[1], bottom: "w:6", bname: jeans[1]}; body = {keys: ["w:3", "w:6"], part: 4, own_bottom: false, cats: 7};
        await list("bottom", "everyday", "w:6 w:8 w:7");   // (1130: w:8 is for every day by another of the game's three marks)
        await list("bottom", "outerwear", "w:7");
        eq((await wear("w:7")).outfit, "w:4", "outdoor trousers get a coat, not the everyday shirt they have on");
        ok(/^Their top isn't outerwear, so another was picked/.test(host.querySelector("#scWardSay").textContent), "1126: " + host.querySelector("#scWardSay").textContent);
        await list("top", "outerwear", "w:4");
        eq((await wear("w:4")).bottom, undefined, "and everyday jeans don't stay with a coat");
      } finally { window.fetch = real; host.remove(); }
    });

    await check("Studio: a lot from the neighbourhood is offered as the backdrop", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      StudioScene.state.sel = []; StudioScene.lotSceneDialog();
      await until(() => q("#scLotId") || /no lot files/.test(q("#scDialog").textContent), "the lot list, or why there's none", 15000);
      if (q("#scLotId")) ok(q("#scLotWhere") && q("#scLotTurn") && q("#scLotGo"), "where the scene is, the turn, Use this lot");
      if (q("#scLotId")) ok(q("#scLotThings")?.checked, "the things on the lot, on for a new lot");
      q("#scDialog [data-sc-dlg-close]").click();
      // (Part 7) Setting: one list, with the neighbourhood's lots in it once they're read
      await until(() => q("#scSetting") && !/Reading the lots/.test(q("#scSetting").textContent), "the Setting list");
      const vals = [...q("#scSetting").options].map(o => o.value), btns = qa("#scRight [data-sc-setting]").map(b => b.dataset.scSetting);
      ok(["plain", "picture"].every(v => vals.includes(v)) && !vals.some(v => v.startsWith("+")), "a plain colour and a picture in the list, nothing that opens a chooser (8.37, item 32): " + vals.join(" "));
      ok(["+pic", "+lotpic", "+room"].every(v => btns.includes(v)), "your own, a lot's picture and a room as buttons under it: " + btns.join(" "));
      const lotsGot = (await api(`/api/studio/lots.json?hood=${encodeURIComponent(StudioScene.state.scene.hood)}`)).lots || [];
      eq(vals.filter(v => /^lot:/.test(v)).length, lotsGot.length, "every lot of the neighbourhood listed");
      ok(btns.includes("+lots"), "A lot, choosing where and which way round… always offered");
      // (Phase 5, P13) a photo from the Album, beside your own picture, kept as a picture of the scene's own
      eq(btns[btns.indexOf("+pic") + 1], "+album", "A photo from the Album… beside Your own picture…");
      eq(q("#scRight [data-sc-setting='+album']").textContent, "A photo from the Album…", "its words");
      {
        const Sa = StudioScene.state, had = data.pictures, realFetch = window.fetch, got = [];
        const png = await new Promise(r => Object.assign(document.createElement("canvas"), {width: 8, height: 6}).toBlob(r, "image/png"));
        data.pictures = [{name: "Snapshot_1.jpg", caption: "A day <b>out</b>", taken: 2}];
        window.fetch = (u, ...a) => { if (String(u).startsWith("/api/pic/")) { got.push(String(u)); return Promise.resolve(new Response(png, {headers: {"Content-Type": "image/png"}})); } return realFetch(u, ...a); };
        try {
          const before = Sa.scene.backdrop, steps = Sa.done.length;
          q("#scRight [data-sc-setting='+album']").click();
          await until(() => q("#scDialog [data-sc-album]"), "the Album's photos");
          ok(q("#scDialog [data-sc-album] img").alt === "A day <b>out</b>" && !q("#scDialog b"), "each with its caption, escaped");
          q("#scDialog [data-sc-album]").click();
          await until(() => /^pic:[0-9a-f]{16}$/.test(Sa.scene.backdrop || ""), "the photo behind the scene");
          ok(got.some(u => u === `/api/pic/${encodeURIComponent(Sa.scene.hood || current)}/Snapshot_1.jpg`), "the full photo fetched from the Album: " + got.join(" "));
          eq(Sa.done.length, steps + 1, "one step");
          key("z", q("#scCv"), {ctrlKey: true});
          await until(() => Sa.scene.backdrop === before, "Undo puts the setting back");
          data.pictures = [];
          q("#scRight [data-sc-setting='+album']").click();   // (the panel was drawn again)
          await until(() => /no photos yet/.test(q("#scDialog")?.textContent || ""), "an empty Album says so");
          q("#scDialog [data-sc-dlg-close]").click();
        } finally { data.pictures = had; window.fetch = realFetch; }
      }
      // (Part 7 review) lots that couldn't be read say so, with Try again, instead of quietly listing none
      const S = StudioScene.state;
      S.lotList = {hood: S.scene.hood, lots: null, err: "the test said no"}; S.sel = []; q("#scTop [data-sc-tool=move]").click();
      await until(() => q("#scLotsAgain"), "Try again for the lots");
      ok(/Couldn't list the lots: the test said no\./.test(q("#scRight").textContent) && q("#scRight [data-sc-setting='+lots']"), "why, and the box with where and turn still offered");
      q("#scLotsAgain").click();
      await until(() => !q("#scLotsAgain") && [...q("#scSetting").options].filter(o => /^lot:/.test(o.value)).length === lotsGot.length, "the lots read again");
      // (Part 7 review) words typed in a caption survive the panel being drawn again, with the focus
      const folds = store.get("scFolds", {}); store.set("scFolds", {...folds, captions: true});   // (as if opened: typing needs it open)
      q("[data-sc-capadd]").click();
      await until(() => q("[data-sc-captext]") && q("[data-sc-fold=captions]").open, "a caption to type in");
      const ta = q("[data-sc-captext]"); ta.focus(); ta.value = "Half typ"; ta.dispatchEvent(new Event("input", {bubbles: true}));
      q("#scTop [data-sc-tool=move]").click(); await sleep(50);
      eq([q("[data-sc-captext]").value, document.activeElement?.dataset?.scCaptext], ["Half typ", ta.dataset.scCaptext], "the words and the focus kept");
      document.activeElement.blur(); await sleep(50);
      q("[data-sc-capdel]")?.click();
      store.set("scFolds", folds);
      await closeScene();
    });

    await check("Studio: a lot's walls, floors and things, and Follow (13d-13g)", async () => {
      // (no game files here: a stand-in lot as the server sends one, drawn as the panel shows it)
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const S = StudioScene.state;
      ok(q("[data-sc-follow]"), "Follow the selected Sim, in View");
      S.scene.lot = {id: 7, name: "Lot 7", where: "front", turn: 0, things: true};
      S.room = {id: "stand-in", key: "room", rec: {place: {x: 0, y: 0, turn: 0}}, slot: undefined,
                stage: {lot: {w: 20, d: 20, spot: [10, 7], level: 1, floors: [[1, 0], [2, 3]]}, things: [[4, "sofaclub", "sofa", "Sofa club", 1, 2, 0, 0]]}};
      S.sel = []; q("#scTop [data-sc-tool=move]").click();
      await until(() => q("#scLotWalls"), "the lot's walls");
      eq(q("#scSetting").value, "lot:7", "Setting names the lot in use");
      ok(q("#scLotAt") && q("#scLotSpin") && q("#scLotStuff")?.checked, "where, turn and the things on it, under the lot's controls");
      ok(q("#scLotOn") && !q("#scLotOn").checked && !q("#scLotOn").disabled, "televisions, computers and fires, off until ticked (8.47)");
      eq(q("#scBg")?.closest(".sc-field")?.querySelector("span")?.textContent, "Sky behind the lot", "the sky, not a background, with a lot in use");
      eq([...q("#scLotWalls").options].map(o => o.textContent), ["Up", "Cut away", "Down"], "walls up, cut away or down");
      eq([...q("#scLotLevel").options].map(o => o.textContent), ["Ground floor", "First floor"], "the floors to stand on");
      eq([...q("#scLotTop").options].map(o => o.value), ["0", "1", "2"], "the floors shown");
      S.room.stage.lot = {...S.room.stage.lot, found: 1, floors: [[1, -0.75], [2, 0], [3, 3]], level: 2}; S.room.stage = {...S.room.stage}; q("#scTop [data-sc-tool=move]").click();
      await until(() => q("#scLotLevel")?.options.length === 3, "a house on a foundation's floors");
      eq([...q("#scLotLevel").options].map(o => o.textContent), ["The ground outside", "Ground floor", "First floor"], "named from the foundation's");
      eq(q("#scLotLevel").value, "2", "stood on its ground floor");
      const w = q("#scLotWalls"); w.value = "cut"; w.dispatchEvent(new Event("change", {bubbles: true}));
      await until(() => q("#scLotTop")?.options[0].textContent === "The floor stood on", "cut away: what's above the floor stood on is hidden");
      {   // (328, 1088) Save picture draws the lot with its walls as they show. (nothing's drawn here: what the picture's own view is told)
        const was = window.S3View, view = S.view, told = [];
        window.S3View = (cv, stages, o) => { told.push(o.lot?.()); return null; };
        S.view ||= {camera: {}, zoom: 1, lift: 0, pan: [0, 0], frame: null, close() {}};
        try { q("#scPhoto").click(); await until(() => q("#scPGo"), "Save picture's box"); q("#scPGo").click(); await until(() => told.length, "the picture's view"); }
        finally { window.S3View = was; S.view = view; }
        ok(told[0]?.walls === "cut" && told[0].top > 2.5 && told[0].top < 3, "the picture's walls are cut away too: " + JSON.stringify(told));
      }
      ok(q("#scLotHome") && !q("#scLotBack"), "Add who lives here; nothing to put back");
      S.lotSel = 4; q("#scTop [data-sc-tool=move]").click();
      await until(() => q("#scLotTake") && q("#scLotDrop"), "a thing on the lot: make it a piece, or take it away");
      ok(/Sitting on it makes it a scene piece/.test(q("#scSide, #scRight")?.textContent || document.body.textContent), "Sims can use a sofa as a piece");
      S.lotSel = null; S.scene.lot = {...S.scene.lot, gone: [4, 9]}; q("#scTop [data-sc-tool=move]").click();
      await until(() => q("#scLotBack"), "Put back");
      ok(/\(2\)/.test(q("#scLotBack").textContent), "both counted");
      S.scene.lot = null; S.room = null;
      await closeScene();
    });

    await check("Studio: a dining set and a room are offered", async () => {
      // (the room's floors and walls come from the game's files, which these checks don't read: only the offer)
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      q("#scAddAny").click(); await until(() => q("#scAddList"), "the Add box");
      ok(q("#scAddList [data-sc-additem='+dining']"), "no dining set in Add…");
      q("#scDialog [data-sc-dlg-close]").click();
      StudioScene.state.sel = []; q("#scTop [data-sc-tool=move]").click(); await sleep(80);
      ok(/room/i.test(q("#scRight [data-sc-setting='+room']")?.textContent || ""), "no room under Setting");
      await closeScene();
    });

    await check("Studio: group poses arrange everyone chosen in one step, undone together", async () => {
      const S = StudioScene.state, a = sim("Arthur"), b = sim("Beatrice");
      await Studio.scene({guids: [a.guid, b.guid]});
      await until(() => sceneOpen() && S.scene.sims.length === 2, "two Sims in the scene");
      S.sel = ["s0", "s1"]; q("[data-sc-pick=s0]").click();
      q("[data-sc-pick=s1]").dispatchEvent(new MouseEvent("click", {bubbles: true, shiftKey: true}));
      await until(() => q("[data-sc-group]"), "the group poses");
      eq(qa("[data-sc-group]").map(x => x.textContent), ["Family portrait", "Wedding", "Team photo", "Party"], "the group poses");
      eq(qa("[data-sc-layout]").map(x => x.textContent), ["In a row", "Two rows", "Half circle", "Rows by height"], "Rows by height (Part 7)");
      ok(qa("[data-sc-group]").every(x => x.title && x.title.split(" ").length <= 12), "a tooltip of 12 words or fewer");
      const where = () => S.scene.sims.map(r => [+r.place.x.toFixed(3), +r.place.y.toFixed(3)]);
      const before = where(), steps = S.done.length;
      q("[data-sc-group=team]").click();
      await until(() => S.done.length === steps + 1, "one step for the group pose");
      const after = where();
      ok(Math.abs(after[0][1] - after[1][1]) > 0.3, `two rows, one behind the other: ${JSON.stringify(after)}`);
      key("z", q("#scCv"), {ctrlKey: true}); await sleep(120);
      eq(where(), before, "one Undo puts everyone back");
      q("[data-sc-group=wedding]").click();
      await until(() => S.done.length === steps + 1 && JSON.stringify(where()) !== JSON.stringify(before), "the wedding");
      eq(S.scene.couple, "", "no couple pose for Sims who can't be drawn");
      await closeScene();
    });

    await check("Studio: Undo and Redo keep only what changed", async () => {
      const S = StudioScene.state;
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      S.sel = []; StudioScene.state.done.length = 0;
      const bg = q("#scBg"), was = S.scene.backdrop, other = [...bg.options].map(o => o.value).find(v => v !== was);
      bg.value = other; bg.dispatchEvent(new Event("change", {bubbles: true})); await sleep(80);
      eq(S.scene.backdrop, other, "the background changed");
      eq(Object.keys(S.done.at(-1).before[0]).sort(), ["backdrop", "camkeys", "camtrack", "captions", "couple", "free", "fx", "light", "lighttrack", "lot", "music", "noshadows", "pair", "refvideo", "room", "timeline", "weather"], "the step keeps only the scene-wide settings");
      key("z", q("#scCv"), {ctrlKey: true}); await sleep(80); eq(S.scene.backdrop, was, "Ctrl+Z");
      key("y", q("#scCv"), {ctrlKey: true}); await sleep(80); eq(S.scene.backdrop, other, "Ctrl+Y");
      key("z", q("#scCv"), {ctrlKey: true, shiftKey: true}); await sleep(80);
      key("z", q("#scCv"), {ctrlKey: true}); await sleep(80); eq(S.scene.backdrop, was, "back to the start");
      ok(q("#scRedo").disabled === false, "Redo is offered");
      await closeScene();
    });

    await check("Studio: a scene is saved, listed, opened again and deleted with Undo", async () => {
      const S = StudioScene.state;
      await Studio.scene({guids: [sim("Arthur").guid]}); await until(() => sceneOpen() && S.scene.sims.length === 1, "Arthur in the scene");
      await until(() => !S.busy, "loading finished", 15000);
      q("#scSave").click(); await until(() => q("#scSaveName"), "the Save box");
      q("#scSaveName").value = "Arthur <b>alone</b>";
      q("#scSaveGo").click(); await until(() => S.id, "saved");
      ok(/Arthur <b>alone<\/b>/.test(q("#scTitle").textContent), "the name is shown as text");
      q("#scSave").click(); await until(() => q("#scSaveAsNew"), "the Save box with Save as a new scene");
      eq(qa("[id=scSaveNew]").length, 1, "the box's own button isn't the File menu's (it fired both)");
      key("Escape", q("#scSaveName"));
      ok(!q("#scDialog").hidden && document.activeElement !== q("#scSaveName"), "(8.37, item 51) Esc in the name box leaves the box, not the Save box");
      key("Escape", document.activeElement); ok(q("#scDialog").hidden, "a second Esc closes the Save box");
      const list = (await api("/api/studio/scenes")).scenes;
      eq(list.map(s => s.name), ["Arthur <b>alone</b>"], "listed by the tracker");
      q("#scOpen").click(); await until(() => q("#scDialog [data-sc-del]"), "the Open box");
      q("#scDialog [data-sc-del]").click(); await until(() => /No saved scenes/.test(q("#scDialog").textContent), "deleted");
      const undo = qa("#toast .toast-act").find(b => b.textContent === "Undo"); ok(undo, "an Undo for the delete"); undo.click();
      for (let i = 0; i < 50 && (await api("/api/studio/scenes")).scenes.length !== 1; i++) await sleep(100);
      eq((await api("/api/studio/scenes")).scenes.length, 1, "put back");
      key("Escape", q("#scDialog button"));
      await closeScene();
      ok(!q("img[src='x']") && !window.__pwned, "a name ran as HTML");
    });

    await check("Studio: the scene is kept while away and comes back with D", async () => {
      await sleep(200);
      const last = await api("/api/studio/autosave");
      ok(last.scene && last.scene.sims.length === 1, "the autosave has Arthur");
      closePanel(true);
      key("d"); await until(() => sceneOpen() && StudioScene.state.scene.sims.length === 1, "D reopens the last scene");
      await closeScene();
    });

    await check("Studio: the panel is always shown, under the picture in a narrow window", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      const dir = getComputedStyle(q(".sc-body")).flexDirection, wide = innerWidth >= 900;
      eq(dir, wide ? "row" : "column", `the panel beside or under the picture at ${innerWidth} px`);
      ok(q("#scRight").offsetHeight > 100 && q("#scRight").offsetWidth > 100, "the panel shows");
      eq(getComputedStyle(q("#scMoveMenu").closest(".sc-grp")).display === "none", !wide, "Movement in the bar, or in ⋯");
      await closeScene();
    });

    await check("Studio: framing guides show the frame Photo keeps, and the grid", async () => {
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      StudioScene.state.sel = []; q("#scTop [data-sc-tool=move]").click(); await sleep(80);
      const g = q("#scGuide"); g.value = "4:5"; g.dispatchEvent(new Event("change", {bubbles: true}));
      const fr = q("#scFrame"); ok(!fr.hidden && fr.classList.contains("masked"), "the frame isn't shown");
      eq(Math.round(fr.offsetWidth / fr.offsetHeight * 100) / 100, 0.8, "4:5");
      const gr = q("#scGrid"); gr.checked = true; gr.dispatchEvent(new Event("change", {bubbles: true}));
      ok(fr.classList.contains("grid") && fr.querySelectorAll("i").length === 4, "the grid's four lines");
      q("#scGuide").value = ""; q("#scGuide").dispatchEvent(new Event("change", {bubbles: true}));
      q("#scGrid").checked = false; q("#scGrid").dispatchEvent(new Event("change", {bubbles: true}));
      ok(fr.hidden, "no frame or grid: nothing over the picture");
      await closeScene();
    });

    await check("Studio: your own picture is kept as the background; a file that isn't a picture is refused", async () => {
      const S = StudioScene.state;
      await Studio.scene({}); await until(() => sceneOpen(), "Scene");
      S.sel = []; q("#scTop [data-sc-tool=move]").click(); await sleep(80);
      // (the photo booth backdrop exactly when the game's files have it: these checks may find a real game install,
      // read by the time they get here or not, so either is right as long as the menu matches what the tracker read)
      const booth = (S.extras || []).some(x => x.key === "photobooth");
      const set = q("#scSetting"); set.value = "picture"; set.dispatchEvent(new Event("change", {bubbles: true}));
      await until(() => q("#scBg") && [...q("#scBg").options].some(o => o.value === "garden"), "A picture's list");
      eq(qa("#scBg option").some(o => o.value === "photobooth"), booth, "the photo booth backdrop offered exactly when the game has it");
      const send = async file => { const inp = q("#scPicFile"), dt = new DataTransfer(); dt.items.add(file); inp.files = dt.files; inp.dispatchEvent(new Event("change", {bubbles: true})); };
      await send(new File(["<svg onload=alert(1)>"], "x.png", {type: "image/png"}));
      await until(() => /Couldn.t use that picture/.test(q("#toast").textContent), "the refusal");
      const c = document.createElement("canvas"); c.width = 300; c.height = 200; c.getContext("2d").fillRect(0, 0, 300, 200);
      await send(new File([await new Promise(r => c.toBlob(r, "image/png"))], "mine.png", {type: "image/png"}));
      await until(() => /^pic:[0-9a-f]{16}$/.test(S.scene.backdrop), "the picture as the background");
      ok((await fetch("/api/studio/picture?id=" + S.scene.backdrop.slice(4))).headers.get("content-type") === "image/jpeg", "kept as a JPEG");
      await StudioScene.step(true); await sleep(80);
      ok(!/^pic:/.test(S.scene.backdrop), "Undo puts the old background back");
      await closeScene();
    });

    await check("Studio: Babies' Open in Scene brings both parents and their possible child", async () => {
      const S = StudioScene.state, a = sim("Arthur"), b = sim("Beatrice");
      openPanel({kind: "baby", a: a.guid, b: b.guid}); await sleep(200);
      await until(() => q("#studioKidsScene"), "Open in Scene on Babies");
      q("#studioKidsScene").click();
      await until(() => sceneOpen() && S.scene.sims.length === 3, "the parents and the child in Scene");
      eq(S.scene.sims.slice(0, 2).map(r => r.guid), [a.guid, b.guid], "the parents first");
      const k = S.scene.sims[2].kid;
      ok(k && k.a === a.guid && k.b === b.guid && k.k === "k1", `the child as Babies rolled them: ${JSON.stringify(k)}`);
      ok(/^c[0-9a-f]+d1$/.test(S.scene.sims[2].guid), "the child's own ID");
      await closeScene();
    });
    await check("Studio: Babies lists photo Sims as parents and opens their child in Scene", async () => {   // (3D plan B)
      const S = StudioScene.state, a = sim("Arthur"), b = sim("Beatrice");
      const made = await api("/api/studio/photosim", {sim: {name: "Pema", sex: "f", fit: {}, tone: 3, eye: "dkbrown", brow: "combed", hair: "black"}});
      ok(/^[0-9a-f]{16}$/.test(made?.id || ""), `the photo Sim saved: ${JSON.stringify(made)}`);
      try {
        openPanel({kind: "baby", a: a.guid, b: b.guid}); await sleep(200);
        await until(() => qa("#babyB optgroup[label=\"Sims you've made\"] option").some(o => o.value === "p" + made.id), "the photo Sim in the second picker");
        const pick = q("#babyB"); pick.value = "p" + made.id; pick.dispatchEvent(new Event("change"));
        await until(() => q("#babyPhotoScene"), "the photo parents' card");
        eq(q("#babyB").value, "p" + made.id, "the photo Sim stays picked");
        ok(!q("#babyColours") && /Pema/.test(q(".baby-card").textContent), "no colour chances, and the photo Sim named");
        // (Phase 5, P20) Share on the photo Sim, here and in Scene's Add list
        const realShare = Studio.share, shared = [];
        Studio.share = (kind, ids) => { shared.push([kind, ...ids]); };
        try {
          q(`[data-baby-share="${made.id}"]`).click();
          eq(shared.pop(), ["photo", made.id], "Babies' Share sends this photo Sim");
        } finally { Studio.share = realShare; }
        q("#babyPhotoScene").click();
        // (the check before leaves three in the last scene, still there for a moment as the window opens)
        await until(() => sceneOpen() && S.scene.sims.length === 3 && S.scene.sims.some(r => r.photo === made.id), "the Sim, the photo Sim and their child in Scene");
        eq(S.scene.sims.slice(0, 2).map(r => r.photo || r.guid), [a.guid, made.id], "the Sim, then the photo Sim");
        const k = S.scene.sims[2].kid;
        ok(k && k.a === a.guid && k.b === "p" + made.id && k.k === "k1", `the child of both: ${JSON.stringify(k)}`);
        q("#scAddAny").click();
        await until(() => q(`[data-sc-sharephoto="${made.id}"]`), "Share beside the photo Sim in Add…");
        Studio.share = (kind, ids) => { shared.push([kind, ...ids]); };
        try {
          q(`[data-sc-sharephoto="${made.id}"]`).click();
          eq(shared.pop(), ["photo", made.id], "Add…'s Share sends this photo Sim");
        } finally { Studio.share = realShare; }
        await closeScene();
        openPanel({kind: "baby", a: a.guid, b: b.guid}); await sleep(200);
        await until(() => q("#babyB optgroup[label=\"Sims you've made\"]"), "the photo Sims listed");
        q("#babyB").value = b.guid; q("#babyB").dispatchEvent(new Event("change"));
        await until(() => q("#babyColours") && !q("#babyPhotoScene"), "two Sims from the save get the full planner again");
      } finally { await api("/api/studio/photosim/delete", {id: made.id}); }
    });
    await check("audit 20 Dec: a photo Sim's Save, clicked twice, saves once", async () => {
      const made = await api("/api/studio/photosim", {sim: {name: "Dawa", sex: "f", fit: {}, tone: 3, eye: "dkbrown", brow: "combed", hair: "black"}});
      const realFetch = window.fetch, posts = [];
      let release = () => {};
      const gate = new Promise(r => { release = r; });
      window.fetch = async (u, o, ...a) => {
        if (String(u) === "/api/studio/photosim" && o?.method === "POST") { posts.push(1); await gate; }
        return realFetch(u, o, ...a);
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        const ps = (await api("/api/studio/photosims")).sims.find(x => x.id === made.id);
        StudioScene.photoDialog(ps);
        await until(() => q("#scPhSave") && !q("#scPhSave").closest("[inert]"), "its Save");
        q("#scPhSave").click(); q("#scPhSave").click();
        await sleep(150);
        release();
        await until(() => /Saved/.test(document.body.textContent), "saved");
        eq(posts.length, 1, "one save sent, not two");
      } finally {
        window.fetch = realFetch; release();
        if (q("#scDialog [data-sc-dlg-close]")) q("#scDialog [data-sc-dlg-close]").click();
        await closeScene();
        await api("/api/studio/photosim/delete", {id: made.id});
      }
    });
    await check("1586, 1587: a photo Sim on furniture or in a couple pose is asked for in that pose, with the other one's age", async () => {
      const made = [], realFetch = window.fetch, asked = {};
      for (const [name, age] of [["Edda", "Adult"], ["Ulf", "Elder"]]) made.push(await api("/api/studio/photosim", {sim: {name, sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black", ...(age === "Elder" ? {age} : {}), v: 2}}));
      window.fetch = async (u, o, ...a) => {
        const s = String(u), give = v => new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}});
        if (s.startsWith("/api/face3d/status")) return give({state: "ready", error: null, progress: null});
        if (!s.startsWith("/api/studio/photo/face.json")) return realFetch(u, o, ...a);
        const p = new URL(s, location.href).searchParams;
        asked[p.get("id")] = [p.get("stance"), p.get("mate")];
        return give({error: "nothing to draw here"});
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        const X = StudioScene, sim = (k, stance, w) => ({guid: made[k].id, photo: made[k].id, name: "", stance, with: w === undefined ? "" : made[w].id, expr: "", hands: "", seat: null, place: {x: k, y: 0, turn: 0}, pose: null});
        const open = async (...sims) => { for (const k in asked) delete asked[k]; await X.openDoc({...X.sceneDoc(), items: [], sims}); await until(() => Object.keys(asked).length === sims.length, "asked for"); };
        await open(sim(0, "o-sit"));
        eq(asked[made[0].id], ["o-sit", null], "sitting: they stood through the seat");
        await open(sim(0, "c-kisscheek-a", 1), sim(1, "c-kisscheek-b", 0));
        eq([asked[made[0].id], asked[made[1].id]], [["c-kisscheek-a", (await api("/api/studio/photosims")).sims.find(x => x.id === made[1].id).age || "Adult"], ["c-kisscheek-b", "Adult"]], "each half, with the other's age");
        await open(sim(0, "u-relax"));
        eq(asked[made[0].id], [null, null], "Studio's own poses come from its own route");
        // 1589: the panel's longest button wraps, so the panel doesn't scroll sideways
        const btn = document.createElement("div"); btn.className = "sc-setbtns"; btn.innerHTML = `<button class="btn small">x</button>`; document.querySelector("#scRight").append(btn);
        eq(getComputedStyle(btn.firstChild).whiteSpace, "normal", "wraps"); btn.remove();
      } finally {
        window.fetch = realFetch;
        await closeScene();
        for (const m of made) await api("/api/studio/photosim/delete", {id: m.id});
      }
    });
    await check("1761, 1765: a scene saved while photo Sims stood in their poses opens in them, and the other half of a couple pose follows a change of age", async () => {
      const made = [], realFetch = window.fetch, asked = {}, turn = {"o-sit": [0.7071, 0, 0, 0.7071], "c-kisscheek-a": [0, 0.6, 0, 0.8]}, up = [0, 0, 0, 1];
      for (const name of ["Edda", "Una"]) made.push((await api("/api/studio/photosim", {sim: {name, sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black", v: 2}})).id);
      const rows = thigh => ["root_trans", "pelvis", "l_thigh", "l_calf", "head", "l_index0"].concat(["l_foot", "r_thigh", "r_calf"]).map((n, k) => [n, k - 1, k, ...(n === "l_thigh" ? thigh : up), 0, 0, k ? 0.1 : 0]);
      let tubGone = false;
      window.fetch = async (u, o, ...a) => {
        const s = String(u), give = v => new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}});
        if (s.startsWith("/api/face3d/status")) return give({state: "ready", error: null, progress: null});
        if (/^\/api\/studio\/[a-z/]*use[^s]/.test(s)) return give({error: "it couldn't be read"});
        if (tubGone && /\/object\/hottub/.test(s)) return give({error: "it isn't in this game"});
        if (/\/object\/hottub/.test(s)) return give({body: {parts: []}, use: "tub", slots: [[0, 0, 0, 0]], label: "Hot tub", sink: -0.911});
        if (!s.startsWith("/api/studio/photo/face.json")) return realFetch(u, o, ...a);
        const p = new URL(s, location.href).searchParams;
        (asked[p.get("id")] ||= []).push([p.get("stance"), p.get("mate")]);
        return give({face: {studio: rows(turn[p.get("stance")] || up), meshes: [], textures: []}});
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        const X = StudioScene, stood = {q: rows(up).map(r => r.slice(3, 7)), t: rows(up).map(r => r.slice(7, 10))}, thigh = () => X.state.actors[0].sk.q[2];
        const sim = (k, stance, w, pose = null) => ({guid: made[k], photo: made[k], name: "", stance, with: w === undefined ? "" : made[w], expr: "", hands: "", seat: null, place: {x: k, y: 0, turn: 0}, pose});
        const open = async (...sims) => { await X.openDoc({...X.sceneDoc(), items: [], sims}); await until(() => X.state.actors.length === sims.length && X.state.actors.every(a => a.sk && !a.busy), "drawn"); };
        const bent = (n, q) => ({q: stood.q.map((x, k) => k === n ? q : x), t: stood.t});
        await open(sim(0, "o-sit", undefined, stood));
        eq(thigh(), turn["o-sit"], "saved standing: sits now");
        await open(sim(0, "o-sit", undefined, bent(4, [0, 0, 0.6, 0.8])));
        eq(thigh(), turn["o-sit"], "with the head turned: sits too");
        await open(sim(0, "o-sit", undefined, bent(2, [0, 0, 0.6, 0.8])));
        eq(thigh(), [0, 0, 0.6, 0.8], "a leg moved by hand is kept");
        delete asked[made[0]]; await open(sim(0, "o-sit", undefined, {q: rows(turn["o-sit"]).map(r => r.slice(3, 7)), t: stood.t}));
        eq([thigh(), (asked[made[0]] || []).filter(([s]) => !s).length], [turn["o-sit"], 0], "(1813) legs as the pose has them: not drawn standing as well");
        // (2383) held out of a cuddle asleep, a pose keeps its shut eyes, in the scene saved too; another pose opens them
        await open(sim(0, "", undefined, {...stood, shut: true}));
        const lid = () => { const v = X.state.view, ex = v.express; let w; v.express = x => { w = x; }; try { X.kit.express(X.state.actors[0]); } finally { v.express = ex; } return w; };
        eq([lid(), X.kit.sceneDoc().sims[0].pose.shut], [{l_eye: 1, r_eye: 1}, true], "held asleep: eyes shut, and saved so");
        await open(sim(0, "", undefined, stood));
        eq([lid(), X.kit.sceneDoc().sims[0].pose.shut], [null, undefined], "held awake: open");
        await open(sim(0, "c-kisscheek-a", 1, stood), sim(1, "c-kisscheek-b", 0, stood));
        eq(thigh(), turn["c-kisscheek-a"], "a couple pose too");
        const {...spec} = (await api("/api/studio/photosims")).sims.find(x => x.id === made[1]);
        delete asked[made[0]]; X.state.actors[0].sk.q[4] = [0, 0, 0.6, 0.8];   // (1765: a head turned by hand)
        X.photoDialog({...spec, age: "Elder"});
        await until(() => q("#scPhSave") && !q("#scPhSave").closest("[inert]"), "its Save");
        q("#scPhSave").click();
        await until(() => (asked[made[0]] || []).length, "the other half drawn again");
        eq(asked[made[0]][0], ["c-kisscheek-a", "Elder"], "for the new age");
        await until(() => !X.state.actors[0].busy && !X.state.actors[0].handed && X.state.actors[0].sk, "and drawn"); eq([thigh(), X.state.actors[0].sk.q[4]], [turn["c-kisscheek-a"], [0, 0, 0.6, 0.8]], "their head still as turned by hand");
        {   // (1973) the tub they were in can't be fetched: shown on the floor, saved as they were
          tubGone = true; await X.openDoc({...X.sceneDoc(), items: [{key: "hottub", place: {x: 0, y: 0, turn: 0}}], sims: [{...sim(0, "", undefined, stood), seat: {item: 0, slot: 0}, place: {x: 0, y: 0, turn: 0, z: -0.911}}]});
          await until(() => X.state.items[0]?.err && X.state.actors[0]?.sk && !X.state.actors[0].busy, "the tub that isn't there"); await until(() => !(X.state.scene.sims[0].place.z || 0), "up on the floor");
          eq([X.sceneDoc().sims[0].place.z, "deep" in X.sceneDoc().sims[0].place], [-0.911, false], "saved down in it"); tubGone = false;
        }
        {   // (1652) kept photos another window let go: sent again if they're still here, else not named
          const here = "a".repeat(16), gone = "b".repeat(16), f0 = window.fetch; window.fetch = async (u, ...x) => /\/api\/studio\/picture\?id=/.test(String(u)) ? new Response("", {status: String(u).endsWith(gone) ? 404 : 200}) : f0(u, ...x);
          try {
            const ph = {keptId: gone, kept: {}, src: {}, more: [{pic: here}, {pic: gone}], unread: [{photo: gone}, {photo: here}]}; await X.kit.photosAgain(ph);
            eq([ph.keptId, ph.kept, ph.more.map(m => m.pic), ph.unread.map(u => u.photo)], ["", null, [here, ""], [here]], "gone ones let go of, the others as they were");
          } finally { window.fetch = f0; }
        }
        for (const [z, now] of [[-0.911, 0], [0.4, 0.4]]) {   // (1823: one sat in a sunken hot tub was left under the floor; one raised by hand is left there)
          const doc = {...X.sceneDoc(), items: [{key: "hottub", place: {x: 0, y: 0, turn: 0}}], sims: [{...sim(0, "u-relax"), seat: {item: 0, slot: 0}, place: {x: 0, y: 0, turn: 0, z}}]};
          await X.openDoc(doc); await until(() => X.state.items[0]?.stage && X.state.actors[0]?.sk && !X.state.actors[0].busy && !X.state.scene.sims[0].stance, "standing"); await sleep(50);
          eq([X.state.scene.sims[0].place.z || 0, X.state.scene.sims[0].seat], [now, null], "a pose in a sunken tub that can't be read: they stand on the floor");
        }
      } finally {
        window.fetch = realFetch;
        await closeScene();
        for (const id of made) await api("/api/studio/photosim/delete", {id});
      }
    });
    await check("8.38: a photo Sim's clothes are drawn as soon as they're changed, one drawing at a time, with a bar while it takes a moment", async () => {
      const made = await api("/api/studio/photosim", {sim: {name: "Edda", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black", outfit: "2c17b74a:0cbffb00", oname: "afbodypirate_black"}});
      const realFetch = window.fetch, asked = [];
      let gate = null;
      window.fetch = async (u, o, ...a) => {
        const s = String(u), give = v => new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}});
        if (s.startsWith("/api/face3d/status")) return give({state: "ready", error: null, progress: gate ? {pct: 40, text: "Making the face"} : null});
        if (!s.startsWith("/api/studio/photo/face.json")) return realFetch(u, o, ...a);
        if (/view=face/.test(s)) return give({error: "nothing to draw here"});   // (the head the marks are placed by)
        asked.push(new URL(s, location.href).searchParams);
        if (gate) await gate.p;
        return give({error: "nothing to draw here"});
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        const ps = (await api("/api/studio/photosims")).sims.find(x => x.id === made.id);
        StudioScene.photoDialog(ps);
        await until(() => q("#scPhOutfit") && /^Couldn't draw their Sim: /.test(q("#scPhProg").textContent), "drawn once, and a failure said");
        eq([asked.length, asked[0].get("lists")], [1, "0"], "asked for once, without what they can do with others");
        gate = {}; gate.p = new Promise(r => { gate.go = r; });
        const sel = q("#scPhOutfit"), pick = v => { sel.value = v; sel.dispatchEvent(new Event("change", {bubbles: true})); };
        pick("");
        await until(() => asked.length === 2, "the new clothes asked for at once");
        eq(JSON.parse(asked[1].get("spec")).outfit, "", "the clothes just chosen");
        eq(q('[data-ph-view="body"]').getAttribute("aria-pressed"), "true", "shown full length, where clothes can be seen");
        pick("2c17b74a:0cbffb00"); pick(""); pick("2c17b74a:0cbffb00");
        await until(() => !q("#scPhWait").hidden && q("#scPhWait [aria-valuenow='40']"), "the tracker's own progress over the Sim");
        eq(asked.length, 2, "changes made meanwhile wait for the one being drawn");
        const open = gate; gate = null; open.go();
        await until(() => asked.length === 3 && q("#scPhWait").hidden, "then the last of them is drawn, and the bar goes");
        eq(JSON.parse(asked[2].get("spec")).outfit, "2c17b74a:0cbffb00", "the last one chosen");
        // the photo cards stay in their own column, however long a file's name
        const col = q("#scPhMore"), card = document.createElement("div");
        card.className = "sc-phmore";
        card.innerHTML = `<div class="sc-phmcard"><canvas width="64" height="64"></canvas><div><label class="sc-field"><span>${"A_long_file_name_".repeat(6)}</span><select><option>${"Turned to the side ".repeat(4)}</option></select></label></div><button type="button" class="x">×</button></div>`;
        col.append(card);
        const edge = col.getBoundingClientRect().right + 1;
        eq([...card.querySelectorAll("*")].filter(e => e.getBoundingClientRect().right > edge).length, 0, "nothing sticks out over their Sim");
      } finally {
        window.fetch = realFetch; gate?.go?.();
        if (q("#scDialog [data-sc-dlg-close]")) q("#scDialog [data-sc-dlg-close]").click();
        await closeScene();
        await api("/api/studio/photosim/delete", {id: made.id});
      }
    });
    await check("2286, 2287: a hairstyle that can't go into the game yet says so when the Sim is opened again, and as soon as the menu moves", async () => {
      const cant = "2c17b74a:0cbffb01", made = await api("/api/studio/photosim", {sim: {name: "Bo", sex: "m", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black", style: cant, sname: "amhairsemibald_black"}});
      const realFetch = window.fetch, says = () => !q("#scPhStyleCant").hidden && q("#scPhStyleCant").style.visibility !== "hidden", topOf = () => q("#scPhStyle").getBoundingClientRect().top;
      window.fetch = async (u, o, ...a) => {
        const s = String(u), give = v => new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}});
        if (s.startsWith("/api/face3d/status")) return give({state: "ready", error: null, progress: null});
        if (!s.startsWith("/api/studio/photo/face.json")) return realFetch(u, o, ...a);
        return give({face: {}, hair_cant: JSON.parse(new URL(s, location.href).searchParams.get("spec") || "{}").style === cant});
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        StudioScene.photoDialog((await api("/api/studio/photosims")).sims.find(x => x.id === made.id));
        await until(() => q("#scPhStyleCant") && says(), "said for the style they were saved in", 60000);
        q("#scPhSteps [data-ph-step=wear]").click(); await until(() => q("#scPhStyle")?.offsetWidth && says(), "on its own tab too");
        const pick = v => { const m = q("#scPhStyle"); m.focus(); m.value = v; m.dispatchEvent(new Event("change", {bubbles: true})); };
        const top = topOf(); pick(""); eq([says(), document.activeElement?.id, topOf()], [false, "scPhStyle", top], "gone at once, the menu still in use and where it was (2293)");
        pick(cant); eq([says(), document.activeElement?.id], [true, "scPhStyle"], "and back at once");
        // (2334) something found while a menu here only has the focus is shown at once, the keyboard's place kept; moved by its own hand it waits till they leave it
        let m = null, since = 0; await until(() => { const now = q("#scPhStyle"); if (now !== m) { m = now; since = performance.now(); } return performance.now() - since > 1500; }, "the window's lists all in (each draws every setting again)");
        pick(cant); await sleep(400); eq(q("#scPhStyle") === m, true, "the menu they moved isn't drawn again under them");
        q("#scPhSteps button").focus(); await until(() => q("#scPhStyle") !== m, "drawn again once they leave it");
        q("#scPhStyle").focus(); const m2 = q("#scPhStyle"); StudioScene.photoRedo("scPhHairBox");
        eq([q("#scPhStyle") === m2, document.activeElement?.id], [false, "scPhStyle"], "a menu that isn't open doesn't hold back what was found (2334)");
        q("#scPhHairBox").insertAdjacentHTML("beforeend", `<input type="checkbox" id="zzTick">`); q("#zzTick").focus(); StudioScene.photoRedo("scPhHairBox"); eq(!!q("#zzTick"), false, "nor does a tick box just ticked");
      } finally {
        window.fetch = realFetch;
        q("#scDialog [data-sc-dlg-close]")?.click();
        if (q("#ask[open]")) qa("#ask button").find(b => /Close|Don't|without/i.test(b.textContent))?.click();
        await closeScene();
        await api("/api/studio/photosim/delete", {id: made.id});
      }
    });
    await check("8.38: a photo Sim just saved closes without asking; a change since, of any kind Save keeps, asks", async () => {
      const made = await api("/api/studio/photosim", {sim: {name: "Rana", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black"}});
      const x = () => q("#scDialog [data-sc-dlg-close]");
      try {
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        const ps = (await api("/api/studio/photosims")).sims.find(v => v.id === made.id);
        // as the window holds one it made itself: what the tracker leaves out when it saves is still there, empty
        StudioScene.photoDialog({...ps, makeup: {}, acc: {}, beard: null});
        await until(() => q("#scPhBody"), "the window");
        ok(!/changed them since/.test(q("#scDialog").textContent), "opened as saved: nothing changed");
        const body = q("#scPhBody"); body.value = "fit"; body.dispatchEvent(new Event("change", {bubbles: true}));
        x().click();
        ok(/latest changes aren't saved/.test(q("#scPhLeave")?.textContent || ""), "a change of body shape asks first");
        q("#scPhSave").click();
        await until(() => !q("#scPhLeave"), "Save answers the question");
        await until(() => q("#scPhSave") && !/changed them since/.test(q("#scDialog").textContent), "saved, so nothing has changed since");
        eq((await api("/api/studio/photosims")).sims.find(v => v.id === made.id).body, "fit", "and it was kept");
        x().click();
        ok(q("#scDialog").hidden, "closed without asking");
      } finally {
        if (q("#scDialog [data-sc-dlg-close]")) { q("#scDialog [data-sc-dlg-close]").click(); q("#scPhLeaveGo")?.click(); }
        await closeScene();
        await api("/api/studio/photosim/delete", {id: made.id});
      }
    });
    await check("8.38: Scene opened with a household chosen starts with them, or offers to when a scene is already there", async () => {
      const S = StudioScene.state, sims = data.sims.filter(s => !s.dead && !s.gone && !s.species).slice(0, 2);
      const near = {guids: [sims[0].guid], name: "the Test household"};
      try {
        await Studio.scene({guids: [sims[1].guid]}); await until(() => sceneOpen() && S.scene.sims.length === 1, "a scene with somebody else");
        await closeScene();
        await Studio.scene({near});
        await until(() => qa("button").some(b => b.textContent === "New scene with the Test household"), "the offer");
        eq(S.scene.sims.map(r => r.guid), [sims[1].guid], "the scene there stays as it was");
        qa("button").find(b => b.textContent === "New scene with the Test household").click();
        await until(() => S.scene.sims.length === 1 && S.scene.sims[0].guid === sims[0].guid, "a new one with them");
        await closeScene();
      } finally { await closeScene(); }
    });
    await check("8.38: a wait's words become a progress bar, with its share done when there is one", async () => {
      const el = document.createElement("div");
      waitText(el, "Comparing the outfits (slower the first time): 40%");
      eq([el.querySelector("[role=progressbar]").getAttribute("aria-valuenow"), el.textContent], ["40", "Comparing the outfits (slower the first time) · 40%"]);
      waitText(el, "The capture helper: 7%, reading the video");
      eq(el.textContent, "The capture helper. reading the video · 7%");
      waitText(el, "Matching the brows…");
      ok(el.querySelector(".prog.busy") && !el.querySelector("[aria-valuenow]"), "no made-up percentage");
    });
    await check("Studio: dance as the game does: the game's own choosers, and a message for Sims who can't dance", async () => {   // (1.05, plan A)
      const S = StudioScene.state, G = window.GameDance;
      ok(G && G.FAMILIES.length === 12, "the twelve dances");
      // (8.47) our own dances: whole seconds long, room for them on the timeline, and every beat a pose with its planted feet on the floor
      const D = window.StudioDances, M = window.S3, down = M.axisQ([1, 0, 0], -Math.PI / 2), rows = [];
      const row = (n, p, q, t) => rows.push([n, p, rows.length, ...q, ...t]), I = [0, 0, 0, 1];
      row("root_trans", -1, I, [0, 0, 1]); row("pelvis", 0, I, [0, 0, 0]); row("spine2", 0, I, [0, 0, 0.4]); row("head", 2, I, [0, 0, 0.3]);
      for (const [sd, x] of [["l", -1], ["r", 1]]) {
        const u = rows.length; row(sd + "_upperarm", 2, down, [x * 0.18, 0, 0.12]); row(sd + "_forearm", u, I, [0, 0.3, 0]); row(sd + "_hand", u + 1, I, [0, 0.25, 0]);
        const g = rows.length; row(sd + "_thigh", 1, down, [x * 0.1, 0, -0.05]); row(sd + "_calf", g, I, [0, 0.45, 0]); row(sd + "_foot", g + 1, I, [0, 0.43, 0]);
      }
      const man = M.skeleton(rows), floor = M.world(man), foot = (sk, sd) => M.world(sk)[sk.at[sd + "_foot"]].t[2] - floor[man.at[sd + "_foot"]].t[2];
      ok(D && D.LIST.length === 17 && new Set(D.LIST.map(x => x[0])).size === 17, "our seventeen dances");
      for (const [key, label] of D.LIST) {
        const bs = D.beats(key), ps = bs.map(b => D.pose(M, man, b));
        ok(bs.length <= 30 && [4, 6, 8].includes(D.length(bs)), `${label}: fits the timeline and goes round (${bs.length} beats, ${D.length(bs)} s)`);
        ok(ps.every(p => p && p.q.every(q => q.every(Number.isFinite))), `${label}: every beat is a pose`);
        ok(bs.every((b, i) => ["l", "r"].every(sd => { const f = b[sd.toUpperCase()] || {}; return f.up || (foot(ps[i], sd) > -0.005 && foot(ps[i], sd) < (f.heel || 0) * 0.0032 + 0.01); })), `${label}: planted feet stay on the floor`);
      }
      eq(D.beats("nothing"), null, "a dance there isn't");
      for (const f of G.FAMILIES) {
        const cs = [...G.clipsOf(f.key)];
        ok(cs.length && !cs.some(c => G.NEVER.test(c)), `${f.key}: no clip the game never picks`);
      }
      const run = (key, o, n = 60, ctx = null) => { const c = G.family(key).make({seed: 7, skill: 5, ...o}); return [...c.first(), ...Array.from({length: n}, () => c.next(ctx))].filter(Boolean).map(m => m.a); };
      eq(run("rave", {}), run("rave", {}), "the same seed, the same dance");
      const quiet = {nice: 5, active: 5, playful: 5, outgoing: 0, neat: 5};
      ok(run("rave", {personality: quiet}).every(a => a.startsWith("a-dance-shy-")), "a shy Sim dances only the shy moves");
      ok(!run("rave", {personality: null}).some(a => a.startsWith("a-dance-shy-")), "a Sim with no personality is never shy");
      const alone = {around: Array(8).fill(0), cardinal: true, outgoing: 5}, crowd = {around: [0, 1, 1, 1, 1, 1, 1, 1], cardinal: true, outgoing: 5};
      ok(!run("rave", {}, 200, alone).some(a => /turn-pos|tile2tile/.test(a)), "no turns or steps with no one near");
      ok(run("rave", {}, 200, crowd).some(a => /turn-pos/.test(a)), "turns with dancers around");
      eq([G.levelOf(4), G.levelOf(5), G.levelOf(749), G.levelOf(750)], [0, 1, 9, 10], "skill levels at the game's totals");
      // (1.05, review) Stop drops the move already picked: its ending comes from the pose before it (mark), not after
      { const c = G.family("rave").make({seed: 7, skill: 5}); let m = null, mv = null;
        for (let i = 0; i < 400 && !(mv && /trans-posa2[bc]/.test(mv.a)); i++) { m = c.mark(); mv = c.next(null); }
        ok(mv && m === "A" && c.end(m).length === 0 && c.end().length === 1, `a dropped change of pose isn't undone at the end (${mv?.a})`); }
      { const c = G.family("close").make({seed: 3, skill: 5}); let m = null, mv = null;
        for (let i = 0; i < 400 && !(mv && /transtoclosedance/.test(mv.a)); i++) { m = c.mark(); mv = c.next(null); }
        ok(mv && (m === "slow" && /slowdance/.test(c.end(m)[0].a)), `a dropped change to the close dance ends slow (${mv?.a})`); }
      const pr = run("practice", {}, 5);
      eq([pr[0], pr.length], ["a-signatureidle-hobby-dance-practiceposes-start", 2], "practice poses: a start and one loop");
      // (1.05) lip sync worked out before a sound plays: silence keeps the mouth shut, a voice opens it, the same each time
      const kt = StudioScene.kit, ab = new AudioBuffer({length: 48000, sampleRate: 48000, numberOfChannels: 1}), ch = ab.getChannelData(0);
      for (let i = 24000; i < 48000; i++) ch[i] = 0.3 * Math.sin(2 * Math.PI * 300 * i / 48000);
      const lt = kt.lipTrack(ab), lt2 = kt.lipTrack(new AudioBuffer({length: 48000, sampleRate: 48000, numberOfChannels: 1}));
      ok(lt.open.length === 60 && lt.open[20] < 0.01 && lt.open[50] > 0.5 && lt.wide[50] < 0, `the mouth from the sound (${lt.open[20]}, ${lt.open[50]}, ${lt.wide[50]})`);
      ok(lt2.open.every(v => v === 0), "silence: no mouth");
      const a = sim("Arthur");
      await Studio.scene({guids: [a.guid]});
      await until(() => sceneOpen() && S.scene.sims.length === 1, "a Sim in the scene");
      eq(kt.blinkSeed(S.actors[0]), kt.blinkSeed(S.actors[0]), "blinks from the Sim's own id");
      // (1.05) a music video's frames get the scene's captions, a bubble pointing where the video has the Sim's head
      const was = S.scene.captions, asked = [];
      S.scene.captions = [{id: "t1", kind: "speech", text: "Hi", x: 0.5, y: 0.25, who: a.guid}];
      try {
        const src = document.createElement("canvas"), out = document.createElement("canvas"); src.width = out.width = 320; src.height = out.height = 180;
        const g = out.getContext("2d");
        kt.compose(src, g, 320, 180, {headShare: guid => { asked.push(guid); return {x: 0.5, y: 0.9}; }});
        ok(kt.fxOn() && asked[0] === a.guid && g.getImageData(160, 45, 1, 1).data[3] > 0 && g.getImageData(160, 110, 1, 1).data[3] > 0, "the bubble and its tail drawn on the frame");
      } finally { S.scene.captions = was; }
      S.sel = ["s0"];
      await StudioScene.gameDance();
      await until(() => /Select a teen or older to dance/.test(q("#toast")?.textContent || ""), "the message for a Sim who can't be drawn");
      ok(!S.playing, "nothing plays");
      await closeScene();
    });
    await check("Studio: 1.06 review: a half-moved couple saved whole, Create-a-Sim's camera for camera points, copies' dance seeds", async () => {
      const S = StudioScene.state, kt = StudioScene.kit, a = sim("Arthur"), b = sim("Beatrice");
      await Studio.scene({guids: [a.guid, b.guid]});
      await until(() => sceneOpen() && S.scene.sims.length === 2, "two Sims in the scene");
      // an old one-spot couple, the first moved as made and the second not yet: saved on the spot they shared
      const [A, B] = S.scene.sims, keep = [{...A.place}, {...B.place}];
      try {
        Object.assign(A, {stance: "c-armonshoulder-a", with: B.guid}); Object.assign(B, {stance: "c-armonshoulder-b", with: A.guid});
        Object.assign(A.place, {x: 0.26, y: 0}); Object.assign(B.place, {x: 0, y: 0});
        A.oneSpot = {x: 0, y: 0, moved: true, to: {x: 0.26, y: 0}}; B.oneSpot = {x: 0, y: 0, moved: false};
        let d = StudioScene.sceneDoc();
        ok(d.sims.every(r => r.place.x === 0 && r.place.y === 0 && !("oneSpot" in r)), "a couple half moved is saved on the spot they shared");
        A.place.x = 0.9; d = StudioScene.sceneDoc();
        eq(d.sims[0].place.x, 0.9, "one the player has moved on since is saved where they put it");
        A.place.x = 0.26; A.oneSpot.moved = B.oneSpot.moved = true; B.oneSpot.to = {x: 0, y: 0}; d = StudioScene.sceneDoc();
        eq(d.sims[0].place.x, 0.26, "both moved: saved where they are");
      } finally {
        delete A.oneSpot; delete B.oneSpot; Object.assign(A, {stance: "", with: ""}); Object.assign(B, {stance: "", with: ""});
        Object.assign(A.place, keep[0]); Object.assign(B.place, keep[1]);
      }
      // a camera point or a music video from Create-a-Sim's camera: drawn by the usual lens at the same size
      const c = kt.cam(), was = {...c, pan: [...c.pan]}, view = {usual: 3.3868, frame: {s: 2}, camera: {dist: 0.669}};
      try {
        Object.assign(c, {cas: {age: "Adult", d: 0.669}, zoom: 0.5});
        const u = kt.camUsual(view);
        ok(Math.abs(u.zoom - 3.3868 / (Math.tan(27 * Math.PI / 180) * 0.669 * 2)) < 1e-9 && u.dist === 3.3868 && u.cas === null, `Create-a-Sim's camera for the usual lens (${u.zoom})`);
        c.cas = null;
        const n = kt.camUsual(view);
        ok(n.zoom === 0.5 && n.dist === 0.669, "any other camera as it is");
      } finally { Object.assign(c, was); }
      // dance seeds: a second copy of one Sim gets its own; a Sim there once keeps theirs
      const x = {rec: {guid: "g1"}}, y = {rec: {guid: "g2"}}, x2 = {rec: {guid: "g1"}};
      eq([StudioScene.gdSeedKey(x, [x, y], "rave", 3), StudioScene.gdSeedKey(y, [x, y], "rave", 3)], ["g1|rave|3", "g2|rave|3"], "seeds as before for Sims there once");
      eq(StudioScene.gdSeedKey(x2, [x, y, x2], "rave", 3), "g1|rave|3|1", "a second copy of one Sim gets a seed of its own");
      await closeScene();
    });
    await check("Studio: phase 3.3: the game's light, sky and weather, each Sim's own dance skill and the tired face", async () => {
      const S = StudioScene.state, L = StudioScene.liveParts, G = window.GameDance, a = sim("Arthur");
      await Studio.scene({guids: [a.guid]});
      await until(() => sceneOpen() && S.scene.sims.length === 1, "a Sim in the scene");
      const lv = h => ({hood: S.scene.hood, clock: {hour: h, text: "x"}, household: {id: 999, name: "Test"}, sims: {[a.guid]: {needs: {energy: 10}}}, weather: {season: "Winter"}});
      eq([L.gameStateOf(lv(6)), L.gameStateOf(lv(7)), L.gameStateOf(lv(18)), L.gameStateOf(lv(19))], ["night", "Winter", "Winter", "night"], "day is 7:00 to 18:59, as the game's Time - Daytime?");
      eq(L.gameStateOf({...lv(12), weather: {season: "Summer", cloudy: true}}), "Overcast", "a cloudy sky is overcast");
      eq(L.gameStateOf({...lv(12), weather: {season: "Summer"}}), "day", "summer uses the day state");
      eq(L.gameStateOf({hood: "x"}), null, "no clock, no state");
      // (research r71) the sky follows what's falling: a dry cloudy day keeps the day sky under the overcast light
      eq(L.skyStateOf({...lv(12), weather: {season: "Summer", cloudy: true}}), "day", "a dry cloudy day has the day sky");
      eq(L.skyStateOf({...lv(12), weather: {season: "Autumn", cloudy: true}}), "Autumn", "and in autumn the autumn sky");
      eq([L.skyStateOf({...lv(12), weather: {season: "Summer", precip: "rain"}}), L.skyStateOf({...lv(12), weather: {season: "Winter", precip: "snow", cloudy: true}})],
         ["Overcast", "Overcast"], "rain or snow falling: the grey sky");
      eq(L.skyStateOf(lv(22)), "night", "night is night");
      const was = {light: S.scene.light, weather: S.scene.weather, backdrop: S.scene.backdrop};
      try {
        L.fadeReset(); L.live = {...lv(23), weather: {season: "Winter", precip: "snow", intensity: "heavy", ground: 2}};
        Object.assign(S.scene, {light: "game", weather: "game", backdrop: "sky"});
        const li = L.gameLights();
        ok(li.length === 6 && li[0][1][2] > li[0][1][0], `night's moonlight is blue (${JSON.stringify(li[0][1])})`);
        eq(L.weatherNow().fall, "snow", "snow falls as in the game");
        eq([L.weatherNow().amount, L.weatherNow().ground], [2, 2], "heavy, and deep on the ground");
        eq(L.gameSky()[2][1], "#59627a", "the ground under a night sky is snowy");
        S.scene.weather = "rain:3";
        eq([L.weatherNow().fall, L.weatherNow().amount, L.weatherNow().ground], ["rain", 3, 0], "torrential rain of its own");
        S.scene.weather = "lying:2";
        eq([L.weatherNow().fall, L.weatherNow().ground], [null, 2], "snow lying, nothing falling");
        const seen = [];
        L.lightUp({setLights: (l, w) => seen.push(["l", w]), setWeather: w => seen.push(["w", w.ground])});
        eq(seen, [["l", true], ["w", 2]], "the game's lights are fixed in the scene, and the weather goes with them");
        if (S.view) {   // (where this window can draw)
          S.scene.weather = "snow:2"; S.view.setWeather(L.weatherNow()); S.view.draw(0, 0, 1, 0);
          eq(S.view.weather().fall, "snow", "the view takes the weather");
          const t0 = performance.now(); for (let i = 0; i < 10; i++) S.view.draw(0, 0, 1, 0);
          ok((performance.now() - t0) / 10 < 200, "drawing with snow falling stays quick");
        }
      } finally { Object.assign(S.scene, was); L.live = null; L.fadeReset(); }
      // each Sim's own dance skill from the save; a number for everyone overrides it; own-skill dances keep theirs
      const f = G.family("rave"), A = S.actors[0], keep = A.sim.hidden;
      try {
        localStorage.removeItem("s2t.scGdSkill");
        A.sim.hidden = {dance: 8}; eq(L.gdSkill(f, A), 8, "a Sim's own skill from the save by default");
        A.sim.hidden = {}; eq(L.gdSkill(f, A), 0, "never danced: 0");
        A.sim.hidden = undefined; eq(L.gdSkill(f, A), 5, "not read from the save: the old 5");
        localStorage.setItem("s2t.scGdSkill", JSON.stringify(3)); eq(L.gdSkill(f, A), 3, "a number for everyone overrides");
        eq(L.gdSkill(G.family("fire"), A), 1, "fire dance keeps its own 0-3 setting");
      } finally { A.sim.hidden = keep; localStorage.removeItem("s2t.scGdSkill"); }
      // the tired face: Energy under 25 in the game, on a rave
      const ex = S.expressions || {};
      if (ex.tired) {
        L.live = lv(12);
        const face = L.tiredFace({}, A, f), k = Object.keys(ex.tired)[0];
        ok(face[k] > 0, "Energy 10: the tired face on a rave");
        eq(L.tiredFace(null, A, G.family("slow")), null, "not on a slow dance");
        L.live = {...lv(12), sims: {[a.guid]: {needs: {energy: 25}}}};
        eq(L.tiredFace(null, A, f), null, "Energy 25 isn't tired (the game's test is under 25)");
        L.live = null;
      }
      await closeScene();
    });
    await check("Studio: (Phase 6 extra) made items and saved Sims as a Sims2Pack from You've made", async () => {
      const realFetch = window.fetch, realClick = HTMLAnchorElement.prototype.click, asked = [], saved = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        const url = String(u);
        if (url.startsWith("/api/studio/recolours?")) return reply({recolours: [{file: "Sims 2 Tracker Cream wall.package", what: "the wall “Cream”", state: "saved", kind: "covering", pack: true},
                                                                          {file: "Sims 2 Tracker Bad.package", what: "the table “Bad”", state: "damaged", kind: "table", pack: true},
                                                                          {file: "Sims 2 Tracker Low.package", what: "the table “Low”", state: "saved", kind: "table", pack: false, noshare: "moving"}]});
        if (url.startsWith("/api/studio/photosim/ingame?")) return reply({sims: [{file: "Anna Photo.package", what: "the saved Sim “Anna”", state: "saved"}]});
        if (url === "/api/studio/made/sims2pack") {
          asked.push(JSON.parse(o.body));
          return reply(asked.length === 1 ? {token: "a".repeat(32), name: "saved Sim Anna.Sims2Pack", size: 9, files: ["Anna Photo.package", "Sims 2 Tracker Blue hair.package"], needs: ["Hair by Someone.package"]}
                                          : {error: "Couldn't make the Sims2Pack: “Sims 2 Tracker Cream wall.package” has changed since the tracker made it, so it isn't packed."});
        }
        return realFetch(u, o, ...a);
      };
      HTMLAnchorElement.prototype.click = function () { if (this.download) saved.push([this.getAttribute("href"), this.download]); else realClick.call(this); };
      try {
        q("#makerBtn").click();
        await until(() => qa("#studioMaker [data-mk-pack]").length, "the made list with Sims2Pack buttons");
        eq(qa("#studioMaker [data-mk-pack]").map(b => b.dataset.mkPack), ["recolours:2", "sims:0"], "(newest first, E15) one for each made file saved properly and switched on (not the damaged one, nor the table still off)");
        eq(qa("#studioMaker [data-mk-share]").map(b => b.dataset.mkShare), ["1", "2"], "(plan 321) no Share button where it can't be shared");
        ok(/“Low”.*can't be shared: a moving painting's pictures aren't kept/.test(q("#mkMade").textContent), "and it says why");
        q('#studioMaker [data-mk-pack="sims:0"]').click();
        await until(() => saved.length, "the pack saved");
        eq([asked[0].files, asked[0].sims, saved[0]], [[], ["Anna Photo.package"], ["/api/studio/share/file?token=" + "a".repeat(32), "saved Sim Anna.Sims2Pack"]], "the saved Sim asked for and its pack saved");
        ok(/Saving “saved Sim Anna\.Sims2Pack” to Windows' Downloads folder, for a friend.*until the Body Shop Installer for Legacy Collection has been run once.*holds 2 files.*Hair by Someone\.package\. Your friend needs that as well\./.test(q("#mkMade").textContent), q("#mkMade").textContent);
        eq(q('#mkMade a[href="https://modthesims.info/d/690428/"]')?.textContent, "Body Shop Installer for Legacy Collection", "(8.35) a named link, no page number");
        ok(qa("#mkMade h4").some(h => h.textContent === "Made for the game") && !qa("#mkMade h4").some(h => h.textContent === "Colours"), "(8.35) tables and walls aren't listed under Colours");
        q('#studioMaker [data-mk-pack="recolours:2"]').click();
        await until(() => /has changed since/.test(q("#mkMade").textContent), "the refusal");
        eq(asked[1].files, ["Sims 2 Tracker Cream wall.package"], "a made item asked for by its file");
      } finally { window.fetch = realFetch; HTMLAnchorElement.prototype.click = realClick; }
      q("#mkClose").click();
      await until(() => !q("#studioMaker"), "Make for the game closed");
    });
    await check("Studio: Make for the game opens from the side bar, lists every kind, and closes with ×", async () => {
      ok(q("#makerBtn"), "the side bar has Make for the game");
      q("#makerBtn").click();
      await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game");
      ok(scripts().includes("/studio/maker.js"), "maker.js loaded");
      eq(qa("#studioMaker [data-mk-kind]").length, StudioMaker.KINDS.filter(k => k.status !== "later").length, "one card a kind, none for later (8.37, item 35)");
      eq(qa("#studioMaker .mk-home > h3.mk-h").map(h => h.textContent).slice(0, 4).join(" | "), "A Sim's looks | Clothes | Homes | You've made", "(Phase 5) the kinds in their groups, then what's been made");
      ok(qa("#studioMaker [data-mk-kind]:disabled").every(b => StudioMaker.KINDS.find(k => k.key === b.dataset.mkKind).status === "later"), "only the later kinds are switched off");
      ok(!q('#studioMaker [data-mk-kind="furniture"] .mk-status'), "furniture colours are ready (no label)");
      ok(qa("#mkUndo, #mkRedo, #mkCheck, #mkPut").every(b => b.hidden), "nothing to undo, check or put in the game before something is chosen");
      await until(() => /Nothing yet|Undo|Couldn't/.test(q("#mkMade")?.textContent || "") && !q("#mkMade .prog"), "the You've made list");
      q('#studioMaker [data-mk-kind="hair"]').click();
      await until(() => q("#mkFind") && StudioMaker.state.items !== null, "the hairstyles");
      ok(qa("#studioMaker [data-mk-from]").length === 4, "start from the game, Downloads, a Sim in Scene or a photo");
      ok(/3D files|Couldn't|Nothing/.test(q("#mkBody").textContent), "the test game's missing 3D files are said plainly");   // (the test game has none)
      q("#mkHome").click();
      await until(() => q('#studioMaker [data-mk-kind="hair"]') && !q("#mkFind"), "All kinds goes back to the start");
      {   // (audit 20 Dec) a second view (another age, a resize) draws on a fresh canvas that still turns: the closed
          // view's canvas had lost its drawing, so the preview went blank
        const M = StudioMaker.state, realView = window.S3View, host = document.createElement("div");
        host.id = "mkStage"; host.innerHTML = '<canvas id="mkCv" tabindex="0"></canvas>';
        q("#studioMaker").append(host);
        let closed = 0;
        window.S3View = cv => ({cv, close() { closed++; }, draw() {}, range: [0, 1.8]});
        try {
          M.stage = {}; M.view = null;
          StudioMaker.makeView();
          const first = q("#mkCv");
          StudioMaker.makeView();
          ok(closed === 1 && q("#mkCv") !== first && M.view.cv === q("#mkCv"), "the second view on a fresh canvas");
          const yaw = M.yaw = 0;
          q("#mkCv").dispatchEvent(new KeyboardEvent("keydown", {key: "ArrowLeft", bubbles: true}));
          ok(Math.abs(M.yaw - (yaw - 0.15)) < 1e-9, "and it still turns with the arrow keys");
          // (8.37, item 52) the keys and wheel of every 3D view: it couldn't tilt or zoom before
          const press = k => q("#mkCv").dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true}));
          press("ArrowDown"); ok(M.tilt !== 0, "↓ tilts it");
          press("+"); ok(Math.abs(M.zoom - 1.15) < 1e-9, "+ zooms in one step");
          q("#mkCv").dispatchEvent(new WheelEvent("wheel", {deltaY: 100, bubbles: true, cancelable: true}));
          ok(Math.abs(M.zoom - 1) < 1e-9, "the wheel zooms out one step");
          press("+"); press("f"); eq([M.tilt, M.zoom], [0, 1], "F fits it again");
          press("ArrowRight"); press("ArrowUp"); press("Home"); eq([M.yaw, M.tilt, M.zoom], [0, 0, 1], "Home goes back to the starting view");
          q("#mkCv").dispatchEvent(new PointerEvent("pointerdown", {button: 0, clientX: 10, clientY: 10, pointerId: 1, bubbles: true}));
          q("#mkCv").dispatchEvent(new PointerEvent("pointermove", {clientX: 40, clientY: 30, pointerId: 1, bubbles: true}));
          q("#mkCv").dispatchEvent(new PointerEvent("pointerup", {clientX: 40, clientY: 30, pointerId: 1, bubbles: true}));
          ok(M.yaw > 0 && M.tilt !== 0, "a drag turns and tilts it");
          M.yaw = 0; M.tilt = 0; M.zoom = 1;
        } finally { window.S3View = realView; M.view = null; M.stage = null; host.remove(); }
      }
      // (stage 2) make-up: open and ready, started only from the game or a photo
      ok(!q('#studioMaker [data-mk-kind="makeup"] .mk-status') && !q('#studioMaker [data-mk-kind="makeup"]').disabled, "make-up is open and ready");
      q('#studioMaker [data-mk-kind="makeup"]').click();
      await until(() => q("#mkFind") && StudioMaker.state.items !== null, "the make-up");
      eq(qa("#studioMaker [data-mk-from]").map(b => b.dataset.mkFrom), ["game", "photo"], "make-up starts from the game or a photo");
      eq(q("#mkFind").placeholder, "Lipstick, brows, red…", "make-up's own search hint");
      q("#mkHome").click();
      await until(() => q('#studioMaker [data-mk-kind="makeup"]'), "back to the start");
      // (stage 2) eye colours: open and ready, from the game or a photo
      ok(!q('#studioMaker [data-mk-kind="eyes"] .mk-status') && !q('#studioMaker [data-mk-kind="eyes"]').disabled, "eye colours are open and ready");
      q('#studioMaker [data-mk-kind="eyes"]').click();
      await until(() => q("#mkFind") && StudioMaker.state.items !== null, "the eye colours");
      eq(qa("#studioMaker [data-mk-from]").map(b => b.dataset.mkFrom), ["game", "photo"], "eye colours start from the game or a photo");
      eq(q("#mkFind").placeholder, "Green, brown, blue…", "eye colours' own search hint");
      q("#mkHome").click();
      await until(() => q('#studioMaker [data-mk-kind="eyes"]'), "back to the start");
      // (Phase 6) paintings: the furniture route kept to the game's paintings, from the game or a photo
      ok(!q('#studioMaker [data-mk-kind="paintings"] .mk-status') && !q('#studioMaker [data-mk-kind="paintings"]').disabled, "paintings are open and ready");
      q('#studioMaker [data-mk-kind="paintings"]').click();
      await until(() => q("#mkFind") && StudioMaker.state.items !== null, "the paintings");
      eq([StudioMaker.state.kind, StudioMaker.state.only, q("#mkWhat").textContent], ["furniture", "paintings", "Paintings"], "made as furniture, listed as paintings");
      eq(qa("#studioMaker [data-mk-from]").map(b => b.dataset.mkFrom), ["game", "photo"], "paintings start from the game or a photo");
      eq(q("#mkFind").placeholder, "Poster, tapestry, canvas…", "paintings' own search hint");
      q("#mkHome").click();
      await until(() => q('#studioMaker [data-mk-kind="walls"]'), "back to the start");
      eq(StudioMaker.state.only, "", "All kinds lets the paintings go");
      q('#studioMaker [data-mk-kind="walls"]').click();
      await until(() => q("#mkFind") && StudioMaker.state.items !== null, "the walls and floors");
      eq([StudioMaker.state.kind, StudioMaker.state.only, q("#mkFind").placeholder], ["walls", "", "Wallpaper, carpet, wood…"], "walls and floors are their own kind");
      eq(qa("#studioMaker [data-mk-from]").map(b => b.dataset.mkFrom), ["game", "photo"], "walls and floors start from the game or a photo");
      q("#mkHome").click();
      await until(() => q('#studioMaker [data-mk-kind="walls"]'), "back to the start");
      q("#mkClose").click();
      await until(() => !q("#studioMaker"), "× to close it");
    });
    await check("Studio: (Phase 6) the Lot maker opens from the side bar on its ways to start, and closes with ×", async () => {
      ok(q("#lotMakerBtn"), "the side bar has the Lot maker");
      ok(!q("#lotsBtn") && toolThere("lotsBtn"), "Lots is the map's tab, with no button of its own (E38)");
      for (const [words, tool] of [["lot history", "Lot maker"], ["lot check", "Lot maker"], ["sims2pack", "Make for the game"], ["find online", "Sim maker"], ["video editor", "Videos"]])
        ok(finderItems(words).some(x => x.kind === "tool" && x.label === tool), `Find anything finds ${tool} for "${words}" (Phase 7)`);
      eq(["son", "song"].map(w => finderItems(w).find(x => x.label === "Make for the game")?.rank), [4, 3], "three letters aren't its \"songs\", four are (1556)");
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && typeof StudioLots?.open === "function", "the Lot maker");
      ok(scripts().includes("/studio/lotmaker.js"), "lotmaker.js loaded");
      eq(qa("#studioLots [data-lm-start]").map(b => b.dataset.lmStart), StudioLots.STARTS.map(s => s.key), "one card a way to start");
      eq(qa("#studioLots [data-lm-start]:not(:disabled)").map(b => b.dataset.lmStart), ["empty", "plan", "building", "photos"], "an empty lot, a floor plan, a real building and photos are ready (stages 2, 3, 7)");
      ok(q("#lmHome").hidden, "no All ways to start on the start");
      await until(() => StudioLots.state.loaded && /Nothing yet|Couldn't/.test(q("#lmBody").textContent), "the lot bin's list, or why not");
      // (stage 2b: the room's controls, with a size and catalogue given by hand, the same on any PC)
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}, {kind: "home", width: 40, depth: 20}], walls: [{guid: "2cd905d3", name: "Paint"}],
                                       floors: [{guid: "8d5b8978", name: "Carpet"}, {guid: "acc12d01", name: "Lino"}], wall: "2cd905d3", floor: "8d5b8978",
                                       roofCovers: [{guid: "0cdcc049", name: "Slate"}], roof: "0cdcc049", roofDefault: "0cdcc049"});
      q('#studioLots [data-lm-start="empty"]').click();
      await until(() => q("#lmPlan") && StudioLots.state.pt, "the main screen's plan");
      // (a lot runs back from the street along its template's first axis: a 40 x 20 template is 2 blocks along the
      // street and 4 back, and its plan is drawn that way round)
      eq(qa("#studioLots [data-lm-size]").map(b => b.textContent), ["3 × 3", "2 × 4"], "sizes along the street, then back");
      q('#studioLots [data-lm-size="40x20"]').click();
      eq([StudioLots.state.w, StudioLots.state.d], [20, 40], "a 40 x 20 template, 20 along the street");
      q('#studioLots [data-lm-size="30x30"]').click();
      // (stage 3: the builder, drawn with the pointer on the plan; a 30 x 30 lot builds on tiles 10 to 19)
      eq(qa("#studioLots [data-lm-tool]").map(b => b.dataset.lmTool), ["select", "room", "wall", "floor", "paint", "roof", "things", "erase"], "the builder's tools (8.37: Select first)");
      eq(qa("#studioLots [data-lm-view]").map(b => b.textContent + b.getAttribute("aria-pressed")), ["Plantrue", "3Dfalse", "Bothfalse"], "Plan, 3D or Both (E36)");
      ok(!q("#lm3dHost"), "the 3D view only once asked for");
      q('#studioLots [data-lm-view="both"]').click();
      ok(q("#lm3dHost") && q("#lmPlan"), "Both: the plan and the 3D view");
      q('#studioLots [data-lm-view="plan"]').click();
      ok(!q("#lm3dHost") && q("#lmPlan"), "Plan again");
      eq([...q("#lmFloor").options].map(o => o.textContent), ["Carpet", "Lino"], "floors from the catalogue");
      eq(q("#lmWall").value, "2cd905d3", "the default wall");
      const S = StudioLots.state, cv = () => q("#lmPlan");
      const at = (x, y) => { const r = cv().getBoundingClientRect(); return {bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * S.pt, clientY: r.top + (y + 1) * S.pt}; };
      const drag = (a, b) => { cv().dispatchEvent(new PointerEvent("pointerdown", at(...a))); cv().dispatchEvent(new PointerEvent("pointermove", at(...b))); cv().dispatchEvent(new PointerEvent("pointerup", at(...b))); };
      const tool = k => q(`#studioLots [data-lm-tool="${k}"]`).click();
      drag([12.5, 12.5], [15.5, 14.5]);
      eq([S.segs.size, S.tiles.size, q("#lmBuilt").textContent], [14, 12, "1 room, 14 walls, 12 floor tiles"], "a 4 by 3 room");
      eq(S.segs.get("12,13,v"), ["2cd905d3", "2cd905d3"], "a new wall has the chosen wall on both sides");
      ok(!q("#lmPut").disabled, "Put is on for a ground-floor room (switched on in 8.05)");
      drag([0.5, 3.5], [2.5, 5.5]);   // (8.37, item 40: partly outside the clear part is clipped to it, and said)
      ok(/Only the clear part/.test(q("#lmPlanNote").textContent) && S.segs.size === 14 + 8 && S.tiles.has("2,3") && !S.tiles.has("1,3"), "a room dragged past the clear part keeps the part on it: " + S.segs.size);
      q("#lmUndoStep").click(); eq(S.segs.size, 14, "one Undo takes it away");
      drag([0.5, 3.5], [1.5, 5.5]);
      ok(/2 tiles from the sides and back and a tile back from the street/.test(q("#lmPlanNote").textContent) && S.segs.size === 14, "no room outside the clear part");
      drag([S.w - 1.5, 3.5], [S.w - 0.5, 5.5]);
      ok(S.segs.size === 14, "nor within 2 tiles of the other side");
      drag([5.5, S.d - 10.5], [7.5, S.d - 9.5]);
      ok(S.segs.size === 14, "nor on the street or the tile behind it (r25)");
      drag([2.5, 2.5], [4.5, 4.5]);
      ok(S.segs.size === 14 + 12, "but right at the corner of the clear part");
      q("#lmUndoStep").click();
      q("#lmUndoStep").click(); eq(S.segs.size, 0, "Undo takes the room away");
      q("#lmRedoStep").click(); eq(S.segs.size, 14, "Redo puts it back");
      const sel = q("#lmFloor"); sel.value = "acc12d01"; sel.dispatchEvent(new Event("change", {bubbles: true}));
      tool("paint"); cv().dispatchEvent(new PointerEvent("pointerdown", at(13.5, 13.5)));
      eq([...new Set(S.tiles.values())], ["acc12d01"], "Paint puts the floor on the whole room");
      cv().dispatchEvent(new PointerEvent("pointerdown", at(18.5, 18.5)));
      ok(/closed room/.test(q("#lmPlanNote").textContent), "Paint outside a room says why not");
      tool("wall"); drag([17, 12], [17.2, 15]);
      eq([S.segs.has("17,12,v"), S.segs.has("17,14,v"), S.segs.size], [true, true, 17], "a straight wall along the grid");
      tool("erase"); drag([11.5, 11.5], [15.5, 15.5]);
      eq([S.segs.size, S.tiles.size], [3, 0], "Erase takes away the room, not the wall beside it");
      // (the plan's x = 17, y 12 to 15, sent as the lot's own tiles: x = 30 - y, y = 30 - 17; mirrored, so its sides swap)
      eq(StudioLots.planOut().walls.map(w => w.slice(0, 4)).sort(), [[16, 13, 15, 13], [17, 13, 16, 13], [18, 13, 17, 13]], "the plan sent to the tracker");
      S.segs.set("17,12,v", ["2cd905d3", "ace48517"]);
      eq(StudioLots.planOut().walls.find(w => w[0] === 18).slice(4), ["ace48517", "2cd905d3"], "the plan's right side is the lot's left");
      // (stage 3b: roofs over rectangles of tiles, in a shape and the lot's one covering, sent as the lot's corners)
      eq([...q("#lmRoof").options].map(o => o.textContent), ["Slate"], "roof coverings from the catalogue, no covering-less choice (18 Dec: it drew no roof)");
      tool("roof"); drag([11.5, 11.5], [14.5, 13.5]);
      eq([S.roofs, q("#lmBuilt").textContent], [[[11, 11, 14, 13, "gable", 0]], "3 walls, 1 roof"], "a gable roof over 4 by 3 tiles, on the ground floor");
      eq(StudioLots.planOut().roofs, [[19, 19, 16, 15, "gable"]], "a roof sent as two of the lot's corners");
      eq(StudioLots.planOut().roof, "0cdcc049", "the default covering unless another is chosen");
      const rs = q("#lmRoof"); rs.value = "0cdcc049"; rs.dispatchEvent(new Event("change", {bubbles: true}));
      const sh = q("#lmRoofShape"); sh.value = "hipped"; sh.dispatchEvent(new Event("change", {bubbles: true}));
      drag([11.5, 15.5], [12.5, 16.5]);
      eq([S.roofs.length, S.roofs[1][4], StudioLots.planOut().roof], [2, "hipped", "0cdcc049"], "a second roof, hipped, in the chosen covering");
      drag([0.5, 3.5], [1.5, 5.5]);   // (8.37: partly outside is clipped, wholly outside refused)
      ok(/ground that isn.t too steep, at least 2 tiles from the sides/.test(q("#lmPlanNote").textContent) && S.roofs.length === 2, "no roof outside the clear part");
      tool("erase"); drag([10.5, 14.5], [13.5, 17.5]);
      eq(S.roofs.map(r => r[4]), ["gable"], "Erase takes away a roof it covers whole, not one it crosses");
      q("#lmUndoStep").click(); eq(S.roofs.length, 2, "Undo puts the roof back");
      // (upper storeys, r16 Q4: built over the ground floor's rooms and floors, sent with a last 1)
      const storey = i => q(`#studioLots [data-lm-level="${i}"]`).click();
      eq(qa("#studioLots [data-lm-level]").map(b => b.textContent), ["Ground floor", "Upstairs"], "the storey switch");
      storey(1); tool("room"); drag([11.5, 11.5], [12.5, 12.5]);
      ok(/Upstairs, a room goes over/.test(q("#lmPlanNote").textContent) && S.segs.size === 0, "nothing upstairs over open ground");
      storey(0); drag([11.5, 11.5], [14.5, 13.5]);
      storey(1); drag([11.5, 11.5], [12.5, 12.5]);
      eq([S.level, S.segs.size, S.tiles.size, S.up[0].tiles.size], [1, 8, 4, 12], "a 2 by 2 room upstairs, over the room below");
      ok(/^2 storeys, 2 rooms, /.test(q("#lmBuilt").textContent), "the lot so far counts both storeys");
      eq(q("#lmWalk").textContent, "2 rooms have no door yet, and upstairs has no stairs yet. Add doors with Things, and stairs with Things, or in the game's Build mode.", "the walk check: no doors or stairs yet");
      const out = StudioLots.planOut();
      eq([out.walls.filter(w => w.length === 7 && w[6] === 1).length, out.floors.filter(f => f.length === 4 && f[3] === 1).length], [8, 4], "upstairs sent with a last 1");
      tool("roof"); drag([11.5, 11.5], [12.5, 12.5]);
      eq(S.roofs[2].slice(4), ["hipped", 1], "a roof drawn upstairs sits on the storey above");
      eq(StudioLots.planOut().roofs[2].slice(4), ["hipped", 1], "and is sent so");
      q("#lmUndoStep").click(); q("#lmUndoStep").click();
      eq([S.up[1].segs.size, S.roofs.length], [0, 2], "Undo takes the upstairs room and its roof away");
      storey(0);
      q("#lmRoofAll").click();
      eq(S.roofs, [[11, 11, 14, 13, "hipped", 0]], "Roof over the whole house: one over the room, in the chosen shape, in place of those drawn (E36)");
      q("#lmUndoStep").click(); eq(S.roofs.length, 2, "one Undo puts the drawn roofs back");
      eq(q("#lmWalk").textContent, "1 room has no door yet. Add doors with Things.", "the walk check on one storey");
      ok(/^Adds nothing new/.test(q("#lmMem").textContent), "the memory line: the game's own things only");
      // (room templates: everyday sizes or typed measurements, placed with one click)
      const rz = q("#lmRoomSize"); rz.value = "1"; rz.dispatchEvent(new Event("change", {bubbles: true}));
      eq([S.tool, S.rw, S.rd, q("#lmRoomW").value], ["room", 4, 4, "4"], "a double bedroom, 4 by 4 m");
      const t0 = S.tiles.size; drag([11.5, 15.5], [11.5, 15.5]);
      eq([S.tiles.size - t0, S.tiles.has("14,18"), S.tiles.has("15,18")], [16, true, false], "one click puts it down, its corner where clicked");
      const rw = q("#lmRoomW"); rw.value = "5"; rw.dispatchEvent(new Event("input", {bubbles: true}));
      eq([S.roomSize, S.rw, q("#lmRoomSize").value], ["own", 5, "own"], "typed sizes are the player's own");
      q("#lmRoomTurn").click(); eq([S.rw, S.rd], [4, 5], "Turn swaps across and down");
      q("#lmUndoStep").click(); eq(S.tiles.size, t0, "Undo takes the sized room away");
      rz.value = ""; q("#lmRoomSize").value = ""; q("#lmRoomSize").dispatchEvent(new Event("change", {bubbles: true}));
      eq([S.roomSize, q("#lmRoomW")], ["", null], "back to dragging a room to size");
      // (stage 3: a floor plan picture under the plan: a made-up plan of one 4 x 3 m room drawn at 20 pixels a metre)
      const pic = document.createElement("canvas");
      pic.width = 200; pic.height = 160;
      const pg = pic.getContext("2d");
      pg.fillStyle = "#fff"; pg.fillRect(0, 0, 200, 160);
      pg.strokeStyle = "#000"; pg.lineWidth = 4; pg.strokeRect(20, 20, 80, 60);
      tool("erase"); drag([9.5, 9.5], [20.5, 20.5]);
      await StudioLots.guideFrom(pic, "Test plan");
      const Gd = StudioLots.guide;
      ok(q('#studioLots [data-lm-tool="move"]'), "Move picture, once there's a picture");
      q("#lmGuideScale").click();
      const pickAt = (x, y) => { for (const k of ["pointerdown", "pointerup"]) cv().dispatchEvent(new PointerEvent(k, at(x, y))); };
      pickAt(Gd.x + 20 * Gd.s, Gd.y + 20 * Gd.s); pickAt(Gd.x + 100 * Gd.s, Gd.y + 20 * Gd.s);
      ok(q("#lmGuideMetres"), "asks how long that is");
      q("#lmGuideSet").click();   // (8.35: no length typed)
      ok(q("#lmGuideMetres") && Gd.picks?.length === 2, "(8.35) no length typed: the two ends kept, still asking");
      ok(/Couldn't set the scale: type the length in metres, such as 3\.5\. Try again\./.test(q("#lmGuide").textContent), "(8.35) and why: " + q("#lmGuide").textContent);
      q("#lmGuideMetres").value = "4"; q("#lmGuideSet").click();
      ok(Math.abs(Gd.s - 0.075) < 0.003, `at the room size Like the game, 4 m is 6 tiles (${Gd.s})`);
      ok(q("#lmScale").closest("label").textContent.startsWith("Scale") && q("#lmScale").value === "1.5", "Scale, Like the game to start with (8.35: not a second Room size)");
      eq(q("#lmGuideScale").textContent, "Mark a length…", "(8.35) the toolbar's button");
      ok(!/Couldn't set the scale/.test(q("#lmGuide").textContent), "(8.35) the error gone once set");
      const scl = q("#lmScale"); scl.value = "1"; scl.dispatchEvent(new Event("change", {bubbles: true}));
      ok(Math.abs(Gd.s - 0.05) < 0.002 && S.roomScale === 1, `Life size: 20 pixels a metre, a tile each (${Gd.s})`);
      Gd.x = 11 - 20 * Gd.s; Gd.y = 12 - 20 * Gd.s;   // (the room's corner on tile corner 11, 12)
      q("#lmGuideTrace").click();
      eq([S.segs.size, q("#lmBuilt").textContent.startsWith("1 room")], [14, true], "Trace walls finds the 4 by 3 room");
      q("#lmUndoStep").click(); eq(S.segs.size, 0, "Undo takes the traced walls away");
      q("#lmGuideRemove").click();
      ok(!Gd.img && !q('#studioLots [data-lm-tool="move"]'), "Remove the picture");
      // (18 Dec, the owner's listing plan: mid-grey walls, a room label, and walls that fall between tile edges. Before,
      // only near-black pixels within a quarter tile of an edge counted, so a plan like this traced almost nothing)
      const grey = Object.assign(document.createElement("canvas"), {width: 200, height: 160}), gg = grey.getContext("2d");
      gg.fillStyle = "#fff"; gg.fillRect(0, 0, 200, 160); gg.fillStyle = "#f0c986"; gg.fillRect(20, 20, 80, 60);
      gg.strokeStyle = "rgb(128,128,128)"; gg.lineWidth = 6; gg.strokeRect(20, 20, 80, 60);
      gg.fillStyle = "#000"; gg.font = "10px sans-serif"; gg.fillText("Kitchen", 40, 46); gg.fillText("4.00 x 3.00 m", 28, 60);
      await StudioLots.guideFrom(grey, "Grey plan");
      eq(StudioLots.planMask(grey).k, 6, "the wall's thickness measured across it");
      Gd.s = 0.05; Gd.x = 9.4; Gd.y = 10.6;   // (its walls' middles at x 10.4 and 14.4, y 11.6 and 14.6: none on an edge)
      const tilesBefore = S.tiles.size;
      q("#lmGuideTrace").click();
      eq([S.tiles.size - tilesBefore, S.tiles.get("12,13")], [12, S.floor], "and lays the floor chosen in the room it closes");
      eq([S.segs.size, q("#lmBuilt").textContent.startsWith("1 room")], [14, true], "Trace walls finds a grey room between the edges, and no text: " + [...S.segs.keys()].join(" "));
      eq([S.segs.has("10,12,h"), S.segs.has("11,13,h"), S.segs.has("10,13,v"), S.segs.has("14,13,v")], [true, false, true, true], "each wall on its nearest edge: " + [...S.segs.keys()].join(" "));
      q("#lmUndoStep").click(); q("#lmGuideRemove").click();
      // (a door gap is bridged, a room isn't: before 18 Dec a side wall crossing the line and a long wall further along
      // it were joined straight across the room between them)
      const gap = Object.assign(document.createElement("canvas"), {width: 420, height: 200}), gp = gap.getContext("2d");
      gp.fillStyle = "#fff"; gp.fillRect(0, 0, 420, 200); gp.fillStyle = "#000";
      gp.fillRect(20, 20, 108, 8); gp.fillRect(20, 172, 108, 8); gp.fillRect(20, 20, 8, 160); gp.fillRect(120, 20, 8, 160);   // (a room)
      gp.fillRect(128, 96, 270, 8);                                                                                        // (a long wall from its side)
      gp.fillRect(200, 20, 60, 8); gp.fillRect(300, 20, 98, 8);                                                            // (a wall with a door gap)
      const Mg = StudioLots.planMask(gap), wallAt = (x, y) => Mg.wall[Math.round(y * Mg.m) * Mg.W + Math.round(x * Mg.m)];
      eq([wallAt(70, 100), wallAt(280, 24)], [0, 1], "the room left open, the door gap bridged");
      // (r26, r28: Find the scale. A made-up plan of two rooms, 4 x 3 m and 3.2 x 3 m inside, at 48 pixels a metre, its
      // labels' sizes as Windows' text reading would give them; the page measures each room round its label)
      const scl2 = q("#lmScale"); scl2.value = "1.5"; scl2.dispatchEvent(new Event("change", {bubbles: true}));
      eq(S.roomScale, 1.5, "back to Like the game");
      const two = Object.assign(document.createElement("canvas"), {width: 420, height: 260}), tg = two.getContext("2d");
      tg.fillStyle = "#fff"; tg.fillRect(0, 0, 420, 260); tg.strokeStyle = "#000"; tg.lineWidth = 8;
      tg.strokeRect(24, 24, 200, 152); tg.strokeRect(224, 24, 161.6, 152);
      tg.lineWidth = 1; tg.font = "11px sans-serif"; tg.fillStyle = "#000"; tg.fillText("Kitchen", 100, 96); tg.fillText("Bathroom", 280, 96);
      await StudioLots.guideFrom(two, "Two rooms");
      const realFetchP = window.fetch, askedP = [];
      window.fetch = (u, o, ...a) => String(u) === "/api/studio/lots/planread"
        ? (askedP.push(JSON.parse(o.body)), Promise.resolve(new Response(JSON.stringify({rooms: [
            {name: "Kitchen", width: 4.0, depth: 3.0, max: false, box: [100, 86, 140, 100]},
            {name: "Bathroom", width: 3.0, depth: 3.2, max: false, box: [280, 86, 330, 100]},
            {name: "Landing", width: 9.0, depth: 9.0, max: false, box: [395, 220, 410, 230]}], area: null, text: ""}), {headers: {"Content-Type": "application/json"}})))
        : realFetchP(u, o, ...a);
      try {
        q("#lmGuideFind").click();
        await until(() => Gd.found, "the plan read and measured");
      } finally { window.fetch = realFetchP; }
      ok(askedP.length === 1 && askedP[0].picture.length > 100, "the picture sent to be read, as PNG");
      eq(Gd.found.map(f => [f.name, f.kept]), [["Kitchen", true], ["Bathroom", true], ["Landing", false]], "two rooms used, one with no room round it left out");
      const perM = 1.5 / Gd.s;
      ok(perM > 45 && perM < 51, `the scale found: ${perM.toFixed(1)} pixels a metre`);
      ok(/from 2 rooms on the plan/.test(q("#lmGuideSaid").textContent) && /fits this lot/.test(q("#lmGuideSaid").textContent), q("#lmGuideSaid").textContent);
      ok(/Kitchen: 4.00 × 3.00 m, used/.test(q("#lmGuide").textContent) && /no closed room round it/.test(q("#lmGuide").textContent), "what was read, and why one was left out");
      // (r29: room checks. A kitchen 2 tiles across is warned about, never refused)
      Gd.found = [{name: "Kitchen", width: 1, depth: 2, kept: true, box: [(12.5 - Gd.x) / Gd.s, (13.5 - Gd.y) / Gd.s, (12.5 - Gd.x) / Gd.s, (13.5 - Gd.y) / Gd.s]}];
      tool("room"); drag([12.5, 12.5], [13.5, 14.5]);
      eq(S.segs.size, 10, "a 2 by 3 room");
      ok(StudioLots.roomChecks().some(x => /Kitchen is 2 × 3 tiles: the game's own kitchens are at least 3 across/.test(x)), "room checks: " + StudioLots.roomChecks().join(" | "));
      ok(/Kitchen is 2 × 3/.test(q("#lmRoomChecks").textContent) && !S.note, "shown beside the plan, and nothing refused");
      q("#lmUndoStep").click();
      ok(/Nothing built yet|No problems found/.test(q("#lmRoomChecks").textContent), "and gone with the room");
      q("#lmGuideRemove").click();
      ok(!q("#studioLots .lm-steps"), "no steps strip on a lot not started from a floor plan");
      S.start = "plan"; tool("room");      // (as the floor plan card starts it, without its file picker)
      eq(qa("#studioLots [data-lm-step]").map(b => b.textContent), ["1. Scale", "2. Inside walls", "3. Outside", "4. Decorate", "5. Furnish"], "the steps strip (owner: floor plans only)");
      ok(!q('[data-lm-step="furnish"]').disabled, "Furnish is ready (stage 4)");
      q('[data-lm-step="decorate"]').click();
      eq([S.tool, q('[data-lm-step="decorate"]').getAttribute("aria-current")], ["paint", "step"], "a step picks its tool");
      ok(/Paint each room/.test(q("#lmPlanNote").textContent), "and says what to do");
      S.start = "empty"; S.step = ""; tool("room");
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× to close it");
    });
    await check("Studio: (Phase 6) a lot being made, used as a scene's set", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}, {guid: "ace48517", name: "Brick", cost: 0}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: false});
      q('#studioLots [data-lm-start="empty"]').click();
      await until(() => q("#lmPlan") && StudioLots.state.pt, "the plan");
      q('#studioLots [data-lm-size="30x30"]').click();
      ok(q("#lmScene").disabled, "Use in a scene waits for something built");
      const L = StudioLots.state, cv = q("#lmPlan"), r = cv.getBoundingClientRect();
      const at = (x, y) => ({bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * L.pt, clientY: r.top + (y + 1) * L.pt});
      cv.dispatchEvent(new PointerEvent("pointerdown", at(12.5, 12.5))); cv.dispatchEvent(new PointerEvent("pointermove", at(15.5, 14.5))); cv.dispatchEvent(new PointerEvent("pointerup", at(15.5, 14.5)));
      ok(!q("#lmScene").disabled, "and is offered once a room is drawn");
      // (r17: 14 wall pieces at §70 and both sides painted at §5, 12 carpet tiles at §3)
      eq(q("#lmPrice").textContent, "About §1,156", "the build cost, at build mode's prices");
      ok(q("#lmPack").disabled && q("#lmPut").disabled, "Save as a Sims2Pack waits with Put in the lot bin for the sitting");
      // (kept as it's built: the plan back from the lot's own tiles is the plan drawn)
      const sorted = o => JSON.stringify(["walls", "floors", "roofs"].map(k => o[k].map(x => JSON.stringify(x)).sort()));
      L.segs.set("12,12,h", ["2cd905d3", "ace48517"]);   // (a wall with two coverings, a roof each storey and an upstairs floor and wall)
      L.up[1].tiles.set("13,13", "8d5b8978"); L.up[1].segs.set("13,13,v", ["ace48517", "2cd905d3"]);
      L.roofs.push([12, 12, 15, 14, "hipped", 0], [13, 13, 13, 13, "gable", 1]);
      const drawn = sorted(StudioLots.planOut());
      StudioLots.fromLot(StudioLots.planOut());
      eq(sorted(StudioLots.planOut()), drawn, "fromLot is planOut the other way");
      await StudioLots.keep();
      const pid = L.planId;
      ok(/^[0-9a-f]{16}$/.test(pid), "kept as one of Lots you're making");
      const view = {body: {parts: []}, room: true, noshadow: true, noframe: true, label: "Lot", slots: [], use: "", lot: {w: 30, d: 30, spot: [20, 15], level: 1, floors: [[1, 0]]}};
      const realFetch = window.fetch, asked = [];
      window.fetch = (u, o, ...a) => {
        if (String(u) === "/api/studio/lots/view") { asked.push(JSON.parse(o.body)); return Promise.resolve(new Response(JSON.stringify(view), {headers: {"Content-Type": "application/json"}})); }
        return realFetch(u, o, ...a);
      };
      try {
        q("#lmScene").click();
        await until(() => !q("#studioLots") && sceneOpen() && StudioScene.state.scene?.lot?.made && StudioScene.state.room?.id?.startsWith("made|"), "Scene on the lot being made", 20000);
        const Sc = StudioScene.state;
        eq([asked[0].kind, asked[0].width, asked[0].plan.walls.length, asked[0].hood === Sc.scene.hood, asked[0].where], ["home", 30, 15, true, "front"], "asked for as the Lot maker's view is, on the scene's neighbourhood, in front of the rooms");
        ok(Math.abs(Sc.room.rec.place.turn - Math.PI / 2) < 1e-9, "As built: a quarter turn, its street side towards the camera");
        Sc.sel = []; q("#scTop [data-sc-tool=move]").click();
        await until(() => q("#scSetting")?.value === "made", "Setting shows the made lot");
        eq(q("#scSetting").selectedOptions[0].textContent, "My lot · from the Lot maker", "named as made in the Lot maker");
        ok(/From the Lot maker/.test(q("#scRight").textContent) && !q("#scLotStuff") && !q("#scLotHome"), "its own controls: turn and walls, no things or household");
        const wh = q("#scLotAt"); wh.value = "inside"; wh.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => asked.length === 2 && Sc.room?.id?.endsWith("|inside"), "Among the buildings asks again");
        eq(asked[1].where, "inside", "where the scene stands, sent");
        // (2283) one that can't be drawn: back to the lot before, and it says why
        const good = window.fetch;
        window.fetch = (u, o, ...a) => String(u) === "/api/studio/lots/view" && /"middle"/.test(o.body) ? Promise.resolve(new Response(JSON.stringify({error: "its walls can't be read"}), {headers: {"Content-Type": "application/json"}})) : good(u, o, ...a);
        q("#scLotAt").value = "middle"; q("#scLotAt").dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => /^Couldn't put the scene on that lot: its walls can't be read/.test(Sc.err || "") && Sc.room?.id?.endsWith("|inside"), "back on the lot before, with the reason");
        eq(Sc.scene.lot.where, "inside", "the lot as it was"); window.fetch = good; Sc.err = "";
        key("z", q("#scCv"), {ctrlKey: true}); key("z", q("#scCv"), {ctrlKey: true});
        await until(() => !Sc.scene.lot?.made, "Undo takes the set away again");
      } finally { window.fetch = realFetch; }
      // (carried on with from Lots you're making, then deleted from the list)
      q("#lotMakerBtn").click();
      await until(() => q(`#studioLots [data-lm-plan="${pid}"]`), "the kept lot listed");
      ok(/My lot Home, 30 × 30 tiles/.test(q(`[data-lm-plan="${pid}"]`).closest("li").textContent), "with its name, kind and size");
      q(`[data-lm-plan="${pid}"]`).click();
      await until(() => q("#lmPlan") && StudioLots.state.planId === pid, "carried on with");
      eq([StudioLots.state.segs.size, StudioLots.state.tiles.size, StudioLots.state.roofs.length, sorted(StudioLots.planOut())], [14, 12, 2, drawn], "the same lot, room and all");
      {   // (Phase 6 extra) a family and their home: photo Sims picked, put in with the lot, the game's steps, Undo all
        const SL = StudioLots.state, keepTested = [SL.tested, SL.roomsTested, SL.roofsTested, SL.upstairsTested], realFetch2 = window.fetch, realAsk = window.ask, sent = [];
        let checked = null;
        const reply2 = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
        const A = "a".repeat(16), tickSim = (id, on) => { const t = q(`[data-lm-fam="${id}"]`); t.checked = on; t.dispatchEvent(new Event("change", {bubbles: true})); };
        window.ask = async () => true;
        window.fetch = (u, o, ...a) => {
          const url = String(u);
          if (url === "/api/studio/photosims") return reply2({sims: [{id: A, name: "Dolma", age: "Teen"}, {id: "b".repeat(16), name: "Tenzin"}]});
          if (url === "/api/studio/lots/check") { checked = sent.length; return reply2({ok: true, resources: 12, size: 20480, problems: []}); }
          if (url === "/api/studio/lots/family") { sent.push(JSON.parse(o.body)); return reply2({ok: true, lot: "cx_00000009.package", sims: ["Sims 2 Tracker Dolma.package"], name: "My lot"}); }
          if (url === "/api/studio/lots/family/undo") { sent.push(JSON.parse(o.body)); return reply2({ok: true}); }
          return realFetch2(u, o, ...a);
        };
        try {
          q("#lmFamLoad").click();
          await until(() => qa("#lmFam [data-lm-fam]").length === 2, "the photo Sims to choose from");
          ok(q("#lmFamPut").disabled, "nothing picked yet");
          SL.tested = false;   // (as before the sitting)
          tickSim(A, true);
          eq(q(`[data-lm-famage="${A}"]`).value, "Teen", "their own age to start with");
          ok(q("#lmFamPut").disabled, "waits, as Put in the lot bin does, for lots to be tested in the game");
          SL.tested = SL.roomsTested = true;
          SL.roofsTested = false; SL.upstairsTested = true;   // (8.26: upstairs is on, so the roof alone holds it, as in 8.05)
          tickSim(A, false); tickSim(A, true);
          ok(q("#lmFamPut").disabled, "its roof still waits for its own test (8.05)");
          SL.roofsTested = SL.upstairsTested = true;
          tickSim(A, false); tickSim(A, true);
          const age = q(`[data-lm-famage="${A}"]`); age.value = "Adult"; age.dispatchEvent(new Event("change", {bubbles: true}));
          ok(!q("#lmFamPut").disabled, "ready once lots are");
          q("#lmFamPut").click();
          await until(() => q("#lmFamUndo"), "put in, with the game's steps");
          eq(checked, 0, "checked before it was put in (1314)");
          eq([sent[0].sims, sent[0].width, sent[0].plan.walls.length], [[{id: A, age: "Adult"}], 30, 15], "the lot as Put sends it, with the family");
          ok(/“My lot” in the lot bin and 1 Sim saved/.test(q("#lmFam").textContent) && qa("#lmFam .lm-steps li").length === 3, "what went in and the steps in the game");
          q("#lmFamUndo").click();
          await until(() => sent.length === 2 && !q("#lmFamUndo"), "Undo all");
          eq(sent[1], {hood: SL.hood, lot: "cx_00000009.package", sims: ["Sims 2 Tracker Dolma.package"]}, "the lot and the Sim taken out");
        } finally { window.fetch = realFetch2; window.ask = realAsk; [SL.tested, SL.roomsTested, SL.roofsTested, SL.upstairsTested] = keepTested; }
      }
      // (8.47) the list being read again as a lot is deleted: the answer from before the delete doesn't put it back
      const realFetchF = window.fetch;
      let letGo = null, late = 0;
      window.fetch = async (u, ...a) => {
        const r = await realFetchF(u, ...a);
        if (String(u).startsWith("/api/studio/lots/start.json") && !late++) await new Promise(done => { letGo = done; });
        return r;
      };
      q("#lmHome").click();
      await until(() => letGo && q(`[data-lm-forget="${pid}"]`), "back to the ways to start");
      // (Phase 6 extra) Share: the sharing window with the lot in it, as for a scene
      q(`[data-lm-share="${pid}"]`).click();
      const askBox = document.querySelector("#ask");
      await until(() => askBox.open && /A lot to send to a friend/.test(askBox.textContent) && /The lot “My lot”: a home lot of 30 by 30 tiles/.test(askBox.textContent), "the sharing window for the lot");
      [...askBox.querySelectorAll("button")].find(b => /Cancel/.test(b.textContent)).click();
      await until(() => !askBox.open, "the sharing window closed");
      ok(q("#studioLots"), "the Lot maker still open");
      q(`[data-lm-forget="${pid}"]`).click();
      await until(() => !q(`[data-lm-plan="${pid}"]`), "Delete takes it off the list");
      letGo();
      await until(() => late > 1, "the list read again after a delete");
      await sleep(300);
      window.fetch = realFetchF;
      ok(!q(`[data-lm-plan="${pid}"]`), "a late answer doesn't put a deleted lot back");
      ok(sceneOpen(), "over Scene, which is still open");
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× closes the Lot maker, not Scene under it");
      ok(sceneOpen(), "Scene stays open");
    });
    await check("8.36 review K10: From a floor plan starts with its steps", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: false});
      q('#studioLots [data-lm-start="plan"]').click();
      await until(() => q("#lmPlan") && StudioLots.state.pt, "the plan");
      eq(StudioLots.state.start, "plan", "the lot remembers it was started from a floor plan");
      eq(qa("#studioLots [data-lm-step]").map(b => b.textContent), ["1. Scale", "2. Inside walls", "3. Outside", "4. Decorate", "5. Furnish"], "the steps strip shows");
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× closes the Lot maker");
    });
    await check("8.38: a floor plan chosen while the lot is still loading is used, though the page was drawn again meanwhile", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: false});
      let asked = null;   // (the box whose file window opened)
      const seen = e => { if (e.target.id === "lmGuideFile") asked = e.target; };
      document.addEventListener("click", seen, true);
      try {
        q('#studioLots [data-lm-start="plan"]').click();
        ok(asked, "the file window opens straight away");
        await until(() => !asked.isConnected, "the page drawn again while the file window is open");
        const cv = Object.assign(document.createElement("canvas"), {width: 60, height: 40});
        cv.getContext("2d").fillRect(5, 5, 40, 20);
        const dt = new DataTransfer(); dt.items.add(new File([await new Promise(r => cv.toBlob(r, "image/png"))], "house plan.png", {type: "image/png"}));
        asked.files = dt.files; asked.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => /house plan\.png/.test(q("#studioLots").textContent), "the picture under the plan");
      } finally { document.removeEventListener("click", seen, true); }
      q("#lmGuideRemove")?.click();
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× closes the Lot maker");
    });
    // ---- 8.37 controls: Make for the game, the video editor and the music video maker (made-up answers from the tracker)
    const k37Reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
    const k37Grey = btoa(String.fromCharCode(...new Uint8Array(16 * 16 * 4).map((_, i) => i % 4 === 3 ? 255 : 128)));
    const k37Png = async colour => { const c = Object.assign(document.createElement("canvas"), {width: 40, height: 40}), g = c.getContext("2d"); g.fillStyle = colour; g.fillRect(0, 0, 40, 40); return new File([await new Promise(r => c.toBlob(r, "image/png"))], "photo.png", {type: "image/png"}); };
    const k37Files = (input, file) => { const dt = new DataTransfer(); dt.items.add(file); input.files = dt.files; input.dispatchEvent(new Event("change", {bubbles: true})); };
    let k37Asked = [];
    const k37Set = (el, v, ...types) => { el.value = v; for (const t of types) el.dispatchEvent(new Event(t, {bubbles: true})); };
    const k37Wall = () => ({textures: [{label: "wall", size: [256, 256], tids: []}, {label: "trim", size: [64, 64], tids: []}], sizes: [[256, 256], [512, 512]], what: "wall", ages: [], tested: true, cost: 5, from: "the game"});
    async function k37Maker(kind, items, plan, run, from = "game") {
      k37Asked = [];
      const realFetch = window.fetch, realCap = Element.prototype.setPointerCapture, colour = store.get("mkColour", null);
      window.fetch = (u, o, ...a) => {
        const s = String(u);
        if (s.startsWith("/api/studio/make/items.json")) { k37Asked.push(new URLSearchParams(s.split("?")[1])); return k37Reply({items, total: items.length, ages: ["teen", "adult"]}); }
        if (s === "/api/studio/make/plan") return k37Reply(plan);
        if (s === "/api/studio/make/preview") return k37Reply({pictures: plan.textures.map((_, k) => ({index: k, w: 16, h: 16, rgba: k37Grey}))});
        return realFetch(u, o, ...a);
      };
      Element.prototype.setPointerCapture = function () {};   // (made-up pointers can't be held)
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        if (q("#mkHome") && !q("#mkHome").hidden) { q("#mkHome").click(); await until(() => q("#studioMaker [data-mk-kind]"), "back to the start"); }
        q(`#studioMaker [data-mk-kind="${kind}"]`).click();
        await until(() => StudioMaker.state.items !== null && q("[data-mk-from]"), "the list");
        if (from !== "game") { q(`[data-mk-from="${from}"]`).click(); await until(() => StudioMaker.state.from === from && StudioMaker.state.items !== null, "start from " + from); }
        await run(StudioMaker.state);
      } finally {
        window.fetch = realFetch; Element.prototype.setPointerCapture = realCap;
        if (colour !== null) store.set("mkColour", colour);
        StudioMaker.state.paintOn = false; StudioMaker.state.dirty = false;
        if (q("#mkClose")) { q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    }
    const k37Wallpaper = async () => {
      await until(() => q('[data-mk-item="w1"]'), "the wallpaper in the list");
      q('[data-mk-item="w1"]').click();
      await until(() => StudioMaker.state.plan && StudioMaker.state.pics && q("#mkTools .mk-sect"), "the editor");
    };
    const k37Item = [{key: "w1", label: "Blue wallpaper", who: "", file: "", what: "wall"}];
    await check("(1580) a made lipstick is named by its new colour, until the player names it", async () => {
      const face = {textures: [{label: "lips", size: [64, 64], tids: [], own: "#c02020"}], sizes: [[64, 64]], what: "lipstick", ages: ["Adult"], sex: "f", tested: true, from: "the game"};
      await k37Maker("makeup", [{key: "l1", label: "Classic red", who: "everyone", file: "", what: "lipstick"}], face, async M => {
        await until(() => q('[data-mk-item="l1"]'), "the lipstick in the list"); q('[data-mk-item="l1"]').click();
        await until(() => M.plan && q("#mkName"), "the editor");
        eq(M.name, "Classic red", "nothing changed: the item's own name");
        const colour = async c => { k37Set(q("#mkColour"), c, "change"); await sleep(60); return [M.name, q("#mkName").value]; };
        eq(await colour("#2040d0"), ["Blue lipstick", "Blue lipstick"], "a blue one");
        eq(await colour("#401060"), ["Dark purple lipstick", "Dark purple lipstick"], "then a dark purple one");
        eq([await colour("#7a4020"), await colour("#f0a0b0"), await colour("#808080")].map(x => x[0]), ["Brown lipstick", "Pale pink lipstick", "Grey lipstick"], "brown, pink and grey");
        k37Set(q("#mkName"), "My own", "input");
        eq(await colour("#20a040"), ["My own", "My own"], "the player's own name stays");
      });
    });
    await check("8.37 controls: in Make for the game, Ctrl+Z and Ctrl+Y work while a slider, colour box or tick box has the keys", async () => {
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        q('[data-mk-pattern="stripes"]').click();
        const sl = q("#mkPatSize");
        sl.focus(); k37Set(sl, "64", "input", "change");
        eq(M.recipes[0].pattern.size, 64, "the slider moved");
        key("z", sl, {ctrlKey: true});
        eq(M.recipes[0].pattern.size, 32, "Ctrl+Z on the slider undid it");
        key("y", q("#mkPatSize"), {ctrlKey: true});
        eq(M.recipes[0].pattern.size, 64, "Ctrl+Y on the slider put it back");
        k37Set(q("#mkColour"), "#ff0000", "change");
        key("z", q("#mkColour"), {ctrlKey: true});
        ok(M.recipes[0].colour !== "#ff0000", "Ctrl+Z on the colour box undid it");
        key("y", q("#mkKeep"), {ctrlKey: true});
        eq(M.recipes[0].colour, "#ff0000", "Ctrl+Y on a tick box redid it");
        const n = M.undo.length;
        key("z", q("#mkName"), {ctrlKey: true});
        eq(M.undo.length, n, "the name box keeps its own Undo");
      });
    });
    await check("1363: Make for the game has Streaks, Ombré and Tips for hair, make-up, eyes, pets and walls, and Even alone for clothes, furniture and skin tones", async () => {
      for (const [kind, want] of [["walls", 4], ["hair", 4], ["makeup", 4], ["eyes", 4], ["pets", 4], ["clothes", 0], ["furniture", 0], ["skins", 0]])
        await k37Maker(kind, [{key: "w1", label: "Something", who: "", file: "", what: "wall", colour: "#aa5533"}], {...k37Wall(), what: kind}, async M => {
          await until(() => q('[data-mk-item="w1"]'), kind + " in the list"); q('[data-mk-item="w1"]').click();
          await until(() => StudioMaker.state.plan && q("#mkTools")?.children.length, kind + "'s tools");
          eq([kind, qa("#mkTools [data-mk-style]").length], [kind, want], "its styles");
        });
    });
    await check("8.37 controls: in Make for the game, See-through makes your picture fainter, not stronger", async () => {
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        k37Files(q("#mkPicFile"), await k37Png("#2040c0"));
        await until(() => q("#mkPicOpacity"), "the picture's sliders");
        eq(q("#mkPicOpacity").value, "0", "a new picture isn't see-through");
        k37Set(q("#mkPicOpacity"), "90", "input", "change");
        eq(M.recipes[0].picture.opacity, 10, "See-through at its most: the picture faint");
      });
    });
    await check("(28 Dec 2026) Make for the game: the writing in your picture into Simlish, a piece put back, and Undo", async () => {
      const cv = Object.assign(document.createElement("canvas"), {width: 640, height: 400}), g = cv.getContext("2d");
      g.fillStyle = "#14532d"; g.fillRect(0, 0, 640, 400); g.fillStyle = "#ffffff"; g.font = "bold 64px Arial"; g.fillText("MARKET", 60, 130); g.fillText("Tea rooms", 60, 300);
      const file = new File([await new Promise(ok => cv.toBlob(ok))], "sign.png", {type: "image/png"});
      const px = c => c.getContext("2d").getImageData(0, 0, 640, 400).data, off = (a, b, y0, y1) => { let n = 0; for (let k = 640 * y0; k < 640 * y1; k++) n += Math.abs(a[4 * k] - b[4 * k]) > 60; return n; };
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        k37Files(q("#mkPicFile"), file); await until(() => q("#mkPicSimlish"), "its button"); const was = M.recipes[0].picture.img;
        const go = async () => { q("#mkPicSimlish").click(); await until(() => q("#ask .sl-pic") || q("#ask .err"), "the writing found", 60000); ok(!q("#ask .err"), q("#ask").textContent); };
        await go();
        const b = qa("#ask [data-sl]"), show = q("#ask canvas"), real = px(cv);
        eq([b.length, q("#askOk").disabled, /^2 pieces of writing changed/.test(q("#slSay").textContent)], [2, false, true], "both lines found");
        ok(off(px(show), real, 60, 150) > 1500 && off(px(show), real, 230, 320) > 1500, "both changed"); eq(off(px(show), real, 180, 210), 0, "nothing between them");
        ok([...px(show).slice(4 * (640 * 20 + 20), 4 * (640 * 20 + 20) + 3)].every((v, k) => Math.abs(v - [20, 83, 45][k]) < 3), "nor round them");
        b[0].click(); eq([b[0].getAttribute("aria-pressed"), off(px(show), real, 60, 150)], ["false", 0], "the first put back as it was"); ok(/^1 piece /.test(q("#slSay").textContent), "and counted");
        b[1].click(); eq(q("#askOk").disabled, true, "nothing to use with both back"); b[0].click(); b[1].click();
        const one = px(show); q("#slOther").click(); ok(off(px(show), one, 0, 400) > 300, "other letters"); q("#askOk").click();
        await until(() => M.recipes[0].picture.img !== was, "on the wall"); ok(off(px(M.recipes[0].picture.img.full), real, 60, 150) > 1500, "the changed picture is the one used");
        await go(); eq(qa("#ask [data-sl]").length, 2, "from the real writing again, not from the Simlish"); const all = qa("#ask [data-sl]"); all.forEach(x => x.click());
        ok(/^All the real writing is back/.test(q("#slSay").textContent) && !q("#askOk").disabled, "every piece real again can be used (2248)"); q("#askOk").click(); const sl = M.recipes[0].picture.img;
        await until(() => M.recipes[0].picture.img !== sl, "the real one on the wall"); eq([off(px(M.recipes[0].picture.img.full), real, 0, 400), !!M.recipes[0].picture.img.real], [0, false], "all of the real writing");
        await until(() => !M.simlish, "done"); q("#mkUndo").click(); eq(M.recipes[0].picture.img === sl, true, "Undo: the Simlish again");
        const kept = StudioMaker.draftOut().state.pics[0]; ok(kept.real && kept.real !== kept.img, "the real picture kept with a draft, or a painting put in the game (2222)");
        q("#mkUndo").click(); eq(M.recipes[0].picture.img === was, true, "Undo puts the real picture back"); eq("real" in StudioMaker.draftOut().state.pics[0], false, "and nothing more kept");
      });
      // (2208 to 2210) old letters all gone, whatever's behind them; and only writing taken for writing
      const SS = window.StudioSimlish, on = (w, h, draw) => { const c = Object.assign(document.createElement("canvas"), {width: w, height: h}); draw(c.getContext("2d", {willReadFrequently: true}), w, h); return c; };
      const word = (colour, font, text, back) => on(600, 400, (x, w, h) => { if (back) { x.fillStyle = back; x.fillRect(0, 0, w, h); } x.fillStyle = colour; x.font = font; x.textAlign = "center"; x.fillText(text, w / 2, 250, 540); });
      const left = async (c, is) => {   // (how much of the real letters is outside what was painted out, in every hundred)
        const p = await SS.read(c), a = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let all = 0, out = 0;
        for (let k = 0; k < a.length / 4; k++) if (is(a.subarray(4 * k, 4 * k + 4))) { const x = k % c.width, y = (k - x) / c.width; all++; if (!p.some(({box: b, letters: L}) => L && x >= b.x - 1 && x <= b.x + b.w + 1 && y >= b.y - 1 && y <= b.y + b.h + 1)) out++; }
        return [p, 100 * out / all];
      };
      for (const f of ["bold 139px Impact", "bold 110px Georgia"]) { const c = word("#111111", f, "OPEN NOW", "#ffffff"), [p, out] = await left(c, q4 => q4[0] < 100); ok(p.length && p.every(x => x.letters.ink === 0) && out < 0.5, f + ": the whole of the letters: " + out.toFixed(1)); }
      for (const [colour, light] of [["#f28c28", false], ["#111111", false], ["#ffffff", true]]) {
        const c = word(colour, "bold 120px Arial", "PIZZA"), [p, out] = await left(c, q4 => q4[3] > 200), now = SS.redraw(c, p).getContext("2d").getImageData(0, 0, 600, 400).data;
        ok(p.length === 1 && out < 0.5, colour + " on see-through: found");
        let other = 0; for (let k = 0; k < now.length; k += 4) if (now[k + 3] > 200 && Math.abs(now[k] - parseInt(colour.slice(1, 3), 16)) > 40) other++;
        eq(other, 0, colour + ": nothing left of the old letters");
      }
      const sun = on(600, 400, (x, w, h) => { const l = x.createLinearGradient(0, 0, 0, h); l.addColorStop(0, "#f7b267"); l.addColorStop(1, "#7a3b69"); x.fillStyle = l; x.fillRect(0, 0, w, h); x.fillStyle = "#fff3c4"; x.beginPath(); x.arc(300, 200, 70, 0, 7); x.fill(); });
      eq(SS.lettersIn(sun.getContext("2d").getImageData(0, 0, 600, 400).data, 600, 400, {x: 215, y: 115, w: 170, h: 170, t: 0}), false, "a pale sun isn't a letter (2247)");
      eq((await SS.read(on(640, 400, (x, w, h) => { const l = x.createLinearGradient(0, 0, w, h); l.addColorStop(0, "#5b7a99"); l.addColorStop(1, "#8fa6b8"); x.fillStyle = l; x.fillRect(0, 0, w, h); x.fillStyle = "#6f8f7a"; x.beginPath(); x.arc(330, 190, 90, 0, 7); x.fill(); }))).length, 0, "nor is a plain shaded picture faint writing");
      eq((await SS.read(on(640, 300, (x, w, h) => { x.fillStyle = "#d0d0d0"; x.fillRect(0, 0, w, h); x.fillStyle = "#c0c0c0"; x.font = "bold 64px Arial"; x.fillText("Coming soon", 100, 170); }), [])).map(p => p.letters), [null], "really faint writing is still writing, too faint to change (2278)");
      const blurred = await SS.read(on(600, 300, (x, w, h) => { x.fillStyle = "#f4efe2"; x.fillRect(0, 0, w, h); x.filter = "blur(1.6px)"; x.fillStyle = "#222222"; x.font = "26px Arial"; x.fillText("The fence paint is in the shed.", 60, 150); }));
      eq(blurred.filter(p => p.letters && !p.keep).length, 1, "small, soft print is still writing (2245)");
      const soft = on(600, 600, (x, w, h) => { const l = x.createRadialGradient(250, 260, 20, 300, 300, 280); l.addColorStop(0, "#e8b99a"); l.addColorStop(1, "#5a3a2c"); x.fillStyle = l; x.fillRect(0, 0, w, h); x.filter = "blur(9px)"; x.fillStyle = "#6b2f2a"; x.fillRect(210, 400, 180, 34); x.fillStyle = "#2a1a16"; x.fillRect(150, 220, 90, 30); x.fillRect(360, 220, 90, 30); }).getContext("2d").getImageData(0, 0, 600, 600).data;
      eq([[200, 390, 200, 56], [140, 210, 110, 50]].map(([x, y, w, h]) => SS.lettersIn(soft, 600, 600, {x, y, w, h, t: 0})).map(l => !l || l.sharp < 0.5), [true, true], "soft shading, as on a face, has soft edges");
      const two = on(640, 400, x => { x.fillStyle = "#14532d"; x.fillRect(0, 0, 640, 400); x.fillStyle = "#ffffff"; x.font = "bold 64px Arial"; x.fillText("MARKET", 60, 130); x.fillText("Tea rooms", 60, 300); }), say = p => p.map(x => [x.box.y > 200, x.keep]);
      eq([say(await SS.read(two, [])), say(await SS.read(two, [{x: 200, y: 105, r: 60}])), say(await SS.read(two, [{x: 90, y: 105, r: 60}]))], [[[false, false], [true, false]], [[false, false], [true, false]], [[false, false], [true, false]]], "a crisp title over a head, or beside one, is still writing (2246, 2256)");
      const over = async (font, text, blur = 0) => (await SS.read(on(640, 400, x => { x.fillStyle = "#14532d"; x.fillRect(0, 0, 640, 400); x.filter = `blur(${blur}px)`; x.fillStyle = "#ffffff"; x.font = font; x.textAlign = "center"; x.fillText(text, 320, 220); }), [{x: 320, y: 200, r: 120}])).map(p => !!p.keep);
      eq([await over("bold 90px Arial", "OK"), await over("bold 64px Arial", "MARKET", 5)], [[true], [true]], "a short one on a head waits for a click, and so does a soft row the finder is sure of (2277)");
      eq(await over("bold 150px Impact", "Hi!", 3), [true], "and a short soft one, less than twice as wide as it's high, it's surer of still (2277)");
      const rows = []; for (const [size, blur] of [[20, 1.5], [24, 2], [30, 2.5], [40, 3]]) rows.push((await SS.read(on(700, 300, (x, w, h) => { x.fillStyle = "#f4f1e8"; x.fillRect(0, 0, w, h); x.filter = `blur(${blur}px)`; x.fillStyle = "#222233"; x.font = `bold ${size}px Arial`; x.fillText("The bakery is open today", 30, 150); }), [])).filter(p => p.letters && !p.keep).length);
      eq(rows, [1, 1, 1, 1], "soft small print isn't one solid shape (2257)");
    });
    await check("a photo Sim's hairstyles: those that can't go into the game come after those that can, but for a bald one (2272)", async () => {
      const st = (name, score, ...cant) => [name, name, "", score, cant.map((c, n) => [name + n, name + n, "", n ? "" : "brown", "", "", c])];
      const got = StudioScene.hairsInOrder([st("kimono", .9, 1, 1), st("bob", .5, 0), st("caesar_bald", .7, 1), st("frosty", .6, 0, 1)], "brown");
      eq(got.map(x => [x[1], x[6]]), [["caesar_bald0", true], ["frosty0", false], ["bob0", false], ["kimono0", true]], "the order, and which can't");
    });
    await check("2399: where a photo shows a bare top and no hairstyle fits, a bald one comes first", async () => {
      const G = 64, map = {L: []}, at = (k, x, y) => { map.L[k] = [x * 8, y * 8, 0]; };   // (the head picture is 512 points a side)
      at(10, 32, 24); at(152, 32, 54); at(105, 27, 32); at(334, 37, 32); at(234, 20, 38); at(454, 44, 38);
      const photo = (f, colour = () => [220, 170, 150]) => { const o = {hair: new Uint8Array(G * G), skin: new Uint8Array(G * G), known: new Uint8Array(G * G).fill(1), tint: new Float32Array(3 * G * G)};
        for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const i = y * G + x, k = f(x, y); o.hair[i] = +(k === "h"); o.skin[i] = +(k === "s"); o.tint.set(colour(x, y), 3 * i); } return o; };
      const head = (x, y) => x > 17 && x < 47 && y > 14 && y < 54, top = (x, y) => head(x, y) && y < 24, side = x => x < 21 || x > 43, B = (o, best = 0.1) => StudioScene.bareTop(o, map, best);
      eq(B(photo((x, y) => head(x, y) ? "s" : "")), "all", "bare all over");
      const sides = photo((x, y) => head(x, y) ? side(x) && y > 22 && y < 40 ? "h" : "s" : "");
      eq([B(sides), B(sides, 0.5)], ["sides", ""], "hair at the sides; and a hairstyle that fits well is kept");
      eq([B(photo((x, y) => top(x, y) ? "h" : head(x, y) ? "s" : "")), B(photo((x, y) => head(x, y) && !top(x, y) ? "s" : ""))], ["", ""], "hair on top, or a hat");
      eq([B(photo((x, y) => head(x, y) ? "s" : "", (x, y) => y < 24 ? [235, 228, 222] : [220, 170, 150])), B(photo((x, y) => head(x, y) ? "s" : "", () => [180, 180, 180]))], ["", ""], "white hair taken for skin, and a black and white photo");
      const st = (name, score) => [name, name, "", score, [[name, name, "", "brown", "", "", +/bald/.test(name)]], StudioScene.bareStyle(name, "sides")];
      eq(StudioScene.hairsInOrder([st("amhairround_brown", .1), st("amhairbald_bare_brown", 0), st("amhairsemibald_brown", 0), st("amhaircaesar_bald_brown", 0)], "brown").map(x => x[1]),
        ["amhairsemibald_brown", "amhairbald_bare_brown", "amhairround_brown", "amhaircaesar_bald_brown"], "and their order");
    });
    await check("8.37 controls: in Make for the game, Undo takes back a change of a wall's picture size", async () => {
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        k37Set(q("#mkCoverSize"), "512x512", "change");
        eq(M.plan.textures[0].size, [512, 512], "the larger picture");
        q("#mkUndo").click();
        eq([M.plan.textures[0].size, q("#mkCoverSize").value], [[256, 256], "256x256"], "Undo takes the size back");
        q("#mkRedo").click();
        eq([M.plan.textures[0].size, q("#mkCoverSize").value], [[512, 512], "512x512"], "and Redo puts it again");
      });
    });
    await check("8.37 controls: in Make for the game, a right-click doesn't paint, and Undo takes a stroke off at once", async () => {
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        q("#mkPaint").click();
        await until(() => M.paintOn && !q("#mkFlat").hidden, "the picture to paint on");
        const cv = q("#mkFlat"), r = cv.getBoundingClientRect(), n = M.undo.length;
        const pe = (type, fx, button = 0) => cv.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, button, pointerId: 1, clientX: r.left + fx * r.width, clientY: r.top + r.height / 2}));
        pe("pointerdown", 0.5, 2); pe("pointerup", 0.5, 2);
        eq([M.undo.length, !!M.recipes[0].paint], [n, false], "a right-click left the picture alone");
        pe("pointerdown", 0.3); pe("pointermove", 0.7); pe("pointerup", 0.7);
        const px = () => [...cv.getContext("2d").getImageData(cv.width / 2, cv.height / 2, 1, 1).data].slice(0, 3);
        eq(px(), [255, 255, 255], "the stroke shows");
        key("z", cv, {ctrlKey: true});
        ok(px()[0] < 200, "Ctrl+Z took the stroke off straight away");
      });
    });
    await check("plan 276: in Make for the game, Ctrl+Z undoes a stroke wherever the keyboard is", async () => {
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        q("#mkPaint").click();
        await until(() => M.paintOn && !q("#mkFlat").hidden, "the picture to paint on");
        const cv = q("#mkFlat"), r = cv.getBoundingClientRect();
        const pe = (type, fx) => cv.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, button: 0, pointerId: 1, clientX: r.left + fx * r.width, clientY: r.top + r.height / 2}));
        const stroke = () => { pe("pointerdown", 0.3); pe("pointermove", 0.7); pe("pointerup", 0.7); };
        const undoKey = () => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key: "z", ctrlKey: true, bubbles: true, cancelable: true}));
        const n = M.undo.length;
        document.activeElement.blur();
        stroke(); eq(M.undo.length, n + 1, "a stroke");
        eq(document.activeElement?.id, "mkFlat", "the keyboard, after painting");
        undoKey(); eq([M.undo.length, !!M.recipes[0].paint], [n, false], "Ctrl+Z straight after the stroke");
        stroke(); document.activeElement.blur(); eq(document.activeElement, document.body, "nothing has the keyboard");
        undoKey(); eq([M.undo.length, !!M.recipes[0].paint], [n, false], "Ctrl+Z with nothing in particular chosen");
        const box = Object.assign(document.createElement("input"), {type: "text"}); M.box.append(box);
        stroke(); box.focus(); undoKey(); eq(M.undo.length, n + 1, "in a box, Ctrl+Z is the typing's");
        box.remove();
      });
    });
    await check("plan 265: Home to Community lot keeps the plan at the same size, asks at another, and Undo knows the kind", async () => {
      const realFetch = window.fetch, realAsk = window.ask, asked = [];
      let answer = false;
      window.fetch = (u, ...a) => /\/api\/studio\/lots\/(preview|plans|things|view|check)/.test(String(u)) ? Promise.resolve(new Response("{}", {headers: {"Content-Type": "application/json"}})) : realFetch(u, ...a);
      window.ask = async o => { asked.push(o); return answer; };
      try {
        await StudioLots.open({});
        const S = StudioLots.state, sizes = [["home", 30], ["community", 30], ["home", 40]].map(([kind, n]) => ({kind, width: n, depth: n}));
        await until(() => S.loaded, "the Lot maker");
        Object.assign(S, {sizes, err: "", walls: [{guid: "2cd905d3", name: "Paint"}], floors: [{guid: "8d5b8978", name: "Carpet"}], wall: "2cd905d3", floor: "8d5b8978"});
        q('#studioLots [data-lm-start="empty"]').click();
        await until(() => q("#lmPlan") && S.pt, "the plan");
        q('#studioLots [data-lm-size="30x30"]').click();
        const build = () => { S.up[0].segs.set("12,12,h", ["2cd905d3", "2cd905d3"]); S.up[0].tiles.set("12,12", "8d5b8978"); };
        const now = () => [S.kind, S.w, S.up[0].segs.size, S.up[0].tiles.size];
        const pick = k => { const r = q(`[name=lmKind][value=${k}]`); r.checked = true; r.dispatchEvent(new Event("change", {bubbles: true})); };
        const shown = () => q("[name=lmKind]:checked").value;
        build(); pick("community");
        eq([now(), asked.length, shown()], [["community", 30, 1, 1], 0, "community"], "the same size: the plan kept, nothing asked");
        q("#lmUndoStep").click(); eq([now(), shown()], [["home", 30, 1, 1], "home"], "Undo puts the kind back");
        q("#lmRedoStep").click(); eq(now(), ["community", 30, 1, 1], "and Redo changes it again");
        q("#lmUndoStep").click();
        q('#studioLots [data-lm-size="40x40"]').click(); await until(() => S.w === 40, "a bigger size, the plan kept (plan 273)");
        eq([now(), asked.length, [...S.up[0].tiles.keys()]], [["home", 40, 1, 1], 0, ["17,22"]], "moved with it, as far from the street, nothing asked");
        q("#lmUndoStep").click(); eq([now(), [...S.up[0].tiles.keys()]], [["home", 30, 1, 1], ["12,12"]], "Undo puts the size and the plan back");
        q('#studioLots [data-lm-size="40x40"]').click(); await until(() => S.w === 40, "bigger again");
        S.up[0].tiles.set("3,20", "8d5b8978"); S.up[0].tiles.set("36,20", "8d5b8978");   // (too wide for 30 tiles)
        q('#studioLots [data-lm-size="30x30"]').click(); await until(() => asked.length === 1, "the question about a size it doesn't fit");
        ok(/doesn't fit/.test(asked[0].html), asked[0].html); eq(now(), ["home", 40, 1, 3], "No keeps it");
        pick("community");
        await until(() => asked.length === 2, "the question, where community lots don't come in this size");
        ok(/community/i.test(asked[1].title), "it says what changes: " + asked[1].title);
        await sleep(30); eq([now(), shown()], [["home", 40, 1, 3], "home"], "No leaves the plan and the kind");
        answer = true; pick("community"); await until(() => S.w === 30, "Yes");
        eq(now(), ["community", 30, 0, 0], "a new lot of that kind");
        q("#lmUndoStep").click(); eq([now(), shown()], [["home", 40, 1, 3], "home"], "Undo brings back the lot and its kind");
      } finally { window.fetch = realFetch; window.ask = realAsk; StudioLots.state.planId = null; await StudioLots.close(); }
    });
    await check("Undo: the same number of steps in every Studio tool, and a painting kept for it costs only what changed", async () => {
      eq(Studio.UNDO, 200, "steps");
      const src = async f => (await fetch("/studio/" + f)).text();
      for (const f of ["scene.js", "maker.js", "lotmaker.js", "videoedit.js"]) {
        const t = await src(f);
        ok(t.includes("Studio.UNDO") && !/(undo|hist|done)\.length > \d\d/.test(t), `${f} keeps a number of its own`);
      }
      const cv = Object.assign(document.createElement("canvas"), {width: 1024, height: 700}), g = cv.getContext("2d");
      const px = c => [...c.getContext("2d").getImageData(0, 0, c.width, c.height).data].reduce((h, v) => Math.imul(h ^ v, 16777619) >>> 0, 7);
      g.fillStyle = "#c04020"; g.fillRect(0, 0, 1024, 700);
      const steps = [{p: [Studio.keepPicture(cv)]}], want = [px(cv)];
      const whole = Studio.picturesSize(steps);
      eq(whole, 1024 * 700 * 4, "the first copy is the whole picture");
      for (let i = 0; i < 40; i++) { g.fillStyle = `rgba(${i * 6}, 90, 200, .7)`; g.fillRect(i * 20, i * 12, 30, 30); steps.push({p: [Studio.keepPicture(cv)]}); want.push(px(cv)); }
      ok(Studio.picturesSize(steps) < whole * 2, "40 strokes cost less than one more picture: " + Studio.picturesSize(steps));
      const back = Object.assign(document.createElement("canvas"), {width: 1024, height: 700});
      for (const i of [40, 17, 0, 33]) { Studio.putPicture(steps[i].p[0], back); eq(px(back), want[i], `step ${i} comes back as it was`); }
    });
    await check("8.37 controls: in Make for the game, the paint view closes on a part that keeps the game's colours", async () => {
      await k37Maker("walls", k37Item, k37Wall(), async M => {
        await k37Wallpaper();
        q("#mkPaint").click();
        await until(() => M.paintOn, "painting");
        q("#mkKeep").checked = true; q("#mkKeep").dispatchEvent(new Event("change", {bubbles: true}));
        ok(!M.paintOn && q("#mkFlat").hidden, "ticking Keep closed the paint view");
        q("#mkKeep").checked = false; q("#mkKeep").dispatchEvent(new Event("change", {bubbles: true}));
        q("#mkPaint").click();
        await until(() => M.paintOn, "painting again");
        M.recipes[1].keep = true;
        k37Set(q("#mkAt"), "1", "change");
        ok(!M.paintOn && q("#mkFlat").hidden, "choosing a kept part closed it too");
      });
    });
    await check("Make for the game: From the game and From Downloads each ask for their own (1071)", async () => {
      const list = [{key: "c1", label: "Gown, red", who: "women", file: "", what: "outfit", name: "g", age: "adult"}, {key: "c2", label: "Bea", who: "women", file: "Bea.package", what: "outfit", name: "s", age: "adult"}];
      await k37Maker("clothes", list, k37Wall(), async M => {
        const age = q("#mkAgeFilter"); k37Set(age, "adult", "input");
        await until(() => M.items && k37Asked.at(-1).get("age") === "adult", "an age chosen");
        q('[data-mk-from="downloads"]').click();
        await until(() => M.items && M.from === "downloads", "From Downloads");
        eq([k37Asked[0].get("from"), k37Asked.at(-1).get("from"), k37Asked.at(-1).get("age"), q("#mkAgeFilter").value], ["game", "downloads", null, ""], "asked for by where they're from, and an age chosen among the game's isn't carried over");
        ok(q('[data-mk-item="c2"]') && !q('[data-mk-item="c1"]'), "only Downloads' shown");
        q('[data-mk-from="photo"]').click();
        await until(() => M.items && M.from === "photo", "From a photo");
        eq(k37Asked.at(-1).get("from"), null, "a photo's colour goes on either");
        // (1110) back in this window after copying a file in: asked for again by itself, the list left as it is until then
        q('[data-mk-from="downloads"]').click(); await until(() => M.items && M.from === "downloads" && q('[data-mk-item="c2"]'), "From Downloads again");
        const card = q('[data-mk-item="c2"]'), n = k37Asked.length;
        window.dispatchEvent(new Event("focus")); await until(() => k37Asked.length === n + 1, "asked again"); await sleep(50);
        ok(q('[data-mk-item="c2"]') === card, "nothing new, so nothing drawn again");
        // (1115) one card for its ages says whose it is with a child's among them
        list.push(...["child", "adult"].map(a => ({key: "n" + a, label: "New one", who: a === "child" ? "girls" : "women", for: "women", file: "New.package", what: "outfit", name: "n", age: a})));
        window.dispatchEvent(new Event("focus")); await until(() => q('[data-mk-item="nadult"]'), "the new file's, with no second click");
        ok(/women and girls/.test(q('[data-mk-item="nadult"]').textContent), q('[data-mk-item="nadult"]').textContent);
        q("#mkHome").click(); await until(() => !M.kind, "the first page"); const all = k37Asked.length;   // (1153)
        window.dispatchEvent(new Event("focus")); await sleep(50); eq(k37Asked.length, all, "no list asked for with none chosen");
      });
    });
    await check("8.37 controls: in Make for the game, a skin tone started from a photo takes the photo's colour", async () => {
      const plan = {textures: [{label: "skin", size: [64, 64], tids: []}], ages: [], tested: true, from: "medium"};
      await k37Maker("skins", [{key: "s1", label: "Medium", who: "everyone", file: "", what: "skin tone", colour: "#aa5533"}], plan, async M => {
        k37Files(q("#mkPhotoFile"), await k37Png("#2040c0"));
        await until(() => q("#mkPhoto"), "the photo");
        const cv = q("#mkPhoto"), r = cv.getBoundingClientRect();
        cv.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, button: 0, pointerId: 1, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2}));
        await until(() => /Colour #2040c0 taken/.test(q("#studioMaker").textContent), "the colour taken");
        q('[data-mk-item="s1"]').click();
        await until(() => M.plan && M.recipes.length, "the editor");
        eq(M.recipes[0].colour, "#2040c0", "the photo's colour, not the tone's own");
      }, "photo");
    });
    await check("8.37 controls: in Make for the game, decor changed while its shape is made shows the change", async () => {
      const info = {height: [5, 200], detail: [200, 2000], width: [2, 100], price: [10, 5000], tested: false, model: {here: false, offered: false, mb: 513}};
      const shape = {pos: [[-10, 0, 0], [10, 0, 0], [0, 8, 45], [0, -8, 45]], uv: [[0, 1], [0.5, 1], [0.25, 0], [0.75, 0]], faces: [0, 1, 2, 1, 0, 3], triangles: 2, across: [20, 16]};
      const realFetch = window.fetch, asked = [], waiting = [];
      window.fetch = (u, o, ...a) => {
        if (String(u).startsWith("/api/studio/decor.json")) return k37Reply(info);
        if (String(u) === "/api/studio/decor/shape") { const b = JSON.parse(o.body); asked.push(b); return new Promise(done => waiting.push(() => done(new Response(JSON.stringify({...shape, height: b.height}), {headers: {"Content-Type": "application/json"}})))); }
        return realFetch(u, o, ...a);
      };
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        q('#studioMaker [data-mk-kind="decor"]').click();
        await until(() => q("#mkDcView"), "the decor form");
        await StudioMaker.decorPhoto(await k37Png("#c08040").then(async f => { const c = Object.assign(document.createElement("canvas"), {width: 400, height: 400}), g = c.getContext("2d"); g.fillStyle = "#303030"; g.fillRect(0, 0, 400, 400); g.fillStyle = "#c08040"; g.fillRect(150, 100, 100, 200); return new File([await new Promise(r => c.toBlob(r, "image/png"))], "vase.png", {type: "image/png"}); }));
        await until(() => q("#mkDcPhoto"), "the photo");
        for (const [x, y] of [[150, 100], [250, 100], [250, 300], [150, 300], [151, 101]]) {
          const cv = q("#mkDcPhoto"), r = cv.getBoundingClientRect(), k = r.width / 400;
          cv.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, button: 0, pointerId: 1, clientX: r.left + x * k, clientY: r.top + y * k}));
        }
        await until(() => StudioMaker.state.dc.closed && !q("#mkDcShape").disabled, "the outline closed");
        k37Set(q('[data-dc="height"]'), "45", "change");
        q("#mkDcShape").click();
        await until(() => waiting.length === 1, "the shape asked for");
        k37Set(q('[data-dc="height"]'), "60", "change");
        waiting.shift()();
        await until(() => waiting.length === 1, "the shape asked for again with the new height");
        waiting.shift()();
        await until(() => StudioMaker.state.dc.shape && !StudioMaker.state.dc.busy, "the shape");
        eq([asked.map(b => b.height), StudioMaker.state.dc.shape.height], [[45, 60], 60], "the shape shown is the one with the new height");
      } finally {
        window.fetch = realFetch;
        while (waiting.length) waiting.shift()();
        if (q("#studioMaker")) { StudioMaker.state.dirty = false; q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    });
    const k37Card = (id, bg, len, join = {k: "xfade", d: 0.5}, more = {}) => ({id, kind: "card", m: "", name: `Card ${bg}`, len: 60, in: 0, out: len, join, cam: "none", vol: 1, sound: false, text: "HELLO", text2: "", font: "bold", colour: "white", bg, ...more});
    async function k37Video(clips, run) {
      if (!window.StudioVideos) await new Promise((done, fail) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/videoedit.js", onload: done, onerror: () => fail(new Error("videoedit.js didn't load"))})));
      await Studio.scene({});
      await until(() => sceneOpen(), "Scene");
      const r = await api("/api/studio/edit/save", {project: {v: 1, name: "Controls check", join: {k: "xfade", d: 0.5}, start: "cut", end: "cut", size: "720", clips, titles: [], sounds: []}});
      const realCap = Element.prototype.setPointerCapture;
      Element.prototype.setPointerCapture = function () {};
      try {
        await StudioVideos.open({id: r.id});
        await until(() => StudioVideos.isOpen && StudioVideos.state.project?.name === "Controls check" && q("#veRows .ve-clip"), "the editor with the video");
        await run(StudioVideos.state, q("#studioVideos"));
      } finally {
        Element.prototype.setPointerCapture = realCap;
        if (StudioVideos.state.drag) StudioVideos.state.drag = null;
        await StudioVideos.kit.flush();
        if (StudioVideos.isOpen) q('#studioVideos [data-act="close"]').click();
        await until(() => !StudioVideos.isOpen, "the editor closed");
        await api("/api/studio/edit/delete", {id: r.id});
        await closeScene();
      }
    }
    const k37Pointer = (type, x, y, el) => el.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, button: 0, isPrimary: true}));
    await check("1114: New video uses an empty My video again, and never one with something in it", async () => {
      await k37Video([k37Card("c0000001", "pink", 4)], async V => {
        const fresh = async was => { q('#studioVideos [data-act="new"]').click(); await until(() => V.id && V.id !== was && /^My video/.test(V.project?.name), "a new video"); return V.id; }, ids = async () => (await api("/api/studio/edit/list")).videos.map(v => v.id).sort();
        const full = V.id, one = await fresh(full), had = await ids();
        await StudioVideos.open({id: full}); await until(() => V.id === full, "the first again");
        eq([await fresh(full), await ids()], [one, had], "the empty one, and no other made beside it");
        await StudioVideos.open({id: full}); await until(() => V.id === full, "back to the first"); await api("/api/studio/edit/delete", {id: one});
      });
    });
    await check("8.37 controls: in the video editor, the end of a clip that cross-fades into the next can be dragged", async () => {
      await k37Video([k37Card("c0000001", "pink", 4), k37Card("c0000002", "blue", 4)], async V => {
        const b = q('#veRows [data-ve="clip:c0000001"]').getBoundingClientRect(), x = b.right - 3, y = b.bottom - 8;
        const hit = document.elementFromPoint(x, y);
        eq([hit?.closest("[data-ve]")?.dataset.ve, hit?.closest(".ve-edge")?.dataset.edge], ["clip:c0000001", "r"], "the first clip's end handle is on top");
        const rows = q("#veRows");
        k37Pointer("pointerdown", x, y, hit); k37Pointer("pointermove", x - V.pps / 2, y, rows); k37Pointer("pointermove", x - V.pps, y, rows); k37Pointer("pointerup", x - V.pps, y, rows);
        eq(V.project.clips[0].out, 3, "dragged a second shorter");
      });
    });
    await check("8.37 controls: in the video editor, the clock at the end of a video matches its length", async () => {
      await k37Video([k37Card("c0000001", "pink", 4), k37Card("c0000002", "blue", 4)], async V => {
        StudioVideos.kit.seek(StudioVideos.layout(V.project).total);
        eq(q("#veTime").textContent, "0:07.5 of 0:07.5", "the time at the end");
      });
    });
    await check("8.37 controls: in the video editor, a split keeps the camera move going across the cut", async () => {
      await k37Video([k37Card("c0000001", "pink", 4, {k: "cut", d: 0.5}, {cam: "in"}), k37Card("c0000002", "blue", 4)], async (V, root) => {
        const cv = document.createElement("canvas"); cv.width = 320; cv.height = 180;
        const g = cv.getContext("2d", {willReadFrequently: true}), frame = t => { StudioVideos.drawAt(g, 320, 180, V.project, t, null); return g.getImageData(0, 0, 320, 180).data; };
        const diff = (a, b) => { let s = 0; for (let i = 0; i < a.length; i += 4) s += Math.abs(a[i] - b[i]); return s / (a.length / 4); };
        const before = frame(2.05);
        StudioVideos.kit.select(null); StudioVideos.kit.seek(2); key("s", root);
        eq(V.project.clips.length, 3, "split in two");
        eq([V.project.clips[0].camTo, V.project.clips[1].camFrom], [0.5, 0.5], "each half has its share of the move");
        const d = diff(before, frame(2.05));
        ok(d < 1, `the picture just after the cut is as it was before the split (${d.toFixed(2)})`);
        await StudioVideos.kit.flush();
        const kept = (await api(`/api/studio/edit/project?id=${V.id}`)).project.clips;
        eq([kept[0].camTo, kept[1].camFrom], [0.5, 0.5], "kept by the tracker");
      });
    });
    await check("8.37 controls: in the video editor, the join box keeps to its join after Undo", async () => {
      await k37Video([k37Card("c0000001", "pink", 4), k37Card("c0000002", "blue", 4), k37Card("c0000003", "green", 4)], async (V, root) => {
        StudioVideos.kit.select(null); StudioVideos.kit.seek(1); key("s", root);
        eq(V.project.clips.length, 4, "split");
        q('#veRows [data-ve="join:2"]').dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, cancelable: true, button: 0, pointerId: 1}));
        await until(() => !q("#veJoinPop").hidden, "the join's box");
        key("z", q("#veJoinPop .chip-btn"), {ctrlKey: true});
        eq(V.project.clips.length, 3, "Undo took the split back");
        q('#veJoinPop [data-act="jk:black"]').click();
        const join = id => V.project.clips.find(c => c.id === id).join.k;
        eq([join("c0000002"), join("c0000003")], ["black", "xfade"], "the join asked about changed, not the next one");
      });
    });
    await check("8.37 controls: in the video editor, a drag on the timeline survives a redraw, and Ctrl+Z waits until it ends", async () => {
      await k37Video([k37Card("c0000001", "pink", 4), k37Card("c0000002", "blue", 4)], async (V, root) => {
        StudioVideos.kit.change(p => { p.name = "Controls check 2"; });   // (something for Undo)
        const n = V.undo.length, el = q('#veRows [data-ve="clip:c0000001"]'), b = el.getBoundingClientRect(), rows = q("#veRows"), x = b.left + b.width / 2, y = b.bottom - 8;
        k37Pointer("pointerdown", x, y, el); k37Pointer("pointermove", x + 20, y, rows);
        StudioVideos.kit.select("clip", "c0000001", false);   // (the timeline drawn again, as when a clip's thumbnail comes in)
        k37Pointer("pointermove", x + 30, y, rows);
        ok(q('#veRows [data-ve="clip:c0000001"]').classList.contains("lift"), "the lifted clip still follows the pointer");
        key("z", root, {ctrlKey: true});
        eq([V.undo.length, V.project.name], [n, "Controls check 2"], "Ctrl+Z waited for the drag to end");
        k37Pointer("pointerup", x + 30, y, rows);
        key("z", root, {ctrlKey: true});
        eq(V.project.name, "Controls check", "then Ctrl+Z works");
      });
    });
    await check("8.37 controls: in the music video maker, a wrong answer to Which one is… can be taken back", async () => {
      await Studio.scene({});
      await until(() => sceneOpen(), "Scene");
      if (!window.StudioMusicVideo) await StudioScene.musicVideo();
      await until(() => window.StudioMusicVideo, "the music video maker's code");
      const mst = StudioMusicVideo.state, was = {box: mst.box, p: mst.p, feats: mst.feats, id: mst.id, url: mst.url, answered: mst.answered};
      const host = document.createElement("div"), realFetch = window.fetch, det = {t: 1, box: [0.1, 0.1, 0.4, 0.9], hip: [0.25, 0.5]};
      host.innerHTML = `<div id="mvBody"></div>`; document.body.append(host);
      window.fetch = (u, ...a) => String(u) === "/api/studio/mv/save" ? k37Reply({id: "0123456789abcdef"}) : realFetch(u, ...a);
      try {
        Object.assign(mst, {box: host, feats: null, id: "", url: "", answered: [], p: {cast: [{sim: "nobody", name: "Ann", t: 1}], opts: null, parts: [], stage: "ask",
          shots: [0, 1].map(s => ({t0: s * 5, t1: s * 5 + 5, people: [{dets: [det]}, {dets: [det]}], who: {0: {i: -1, how: "ask", guess: 0}}}))}});
        StudioMusicVideo.askStep();
        ok(/Which one is Ann\?/.test(host.textContent) && /2 questions left/.test(host.textContent) && !host.querySelector("#mvAskBack"), "the first question, nothing to take back yet");
        host.querySelector('[data-mv-ans="1"]').click();
        await until(() => /One question left/.test(host.textContent), "the next question");
        host.querySelector("#mvAskBack").click();
        await until(() => /2 questions left/.test(host.textContent), "back to the first question");
        ok(!mst.p.shots[0].ans && mst.p.shots[0].who[0].how === "ask", "the answer taken back");
        host.querySelector("#mvSkipAll").click();
        await until(() => host.querySelector("#mvGo"), "the choices");
        host.querySelector("#mvAskBack").click();
        await until(() => /2 questions left/.test(host.textContent), "Back from the choices asks again");
      } finally { window.fetch = realFetch; Object.assign(mst, was); host.remove(); await closeScene(); }
    });
    // (8.37 controls, Scene) a piece on Scene's picture with a stand-in view, as no 3D files are read here: the piece
    // shows at (200, 150) on the canvas, and the view's numbers are simple; state is checked, not pixels
    const sc37 = async (guids = []) => {
      const S = StudioScene.state;
      await Studio.scene(guids.length ? {guids} : {}); await until(() => sceneOpen() && S.scene && q("#scCv"), "Scene");
      if (guids.length) await until(() => S.scene.sims.length === guids.length && S.actors.every(a => !a.busy), "the Sims in the scene");
      S.scene.items = [{key: "chair", label: "Test chair", place: {x: 0, y: 0, turn: 0}}];
      S.items = [{key: "chair", rec: S.scene.items[0], stage: null, use: "", slots: [], label: "Test chair", err: "", slot: 0}];
      Object.assign(S.scene.camera, {zoom: 1, cas: null});
      S.sel = []; S.lotSel = null; S.done.length = 0; S.undone = []; S.tool = "move"; S.joint = "";
      S.view = view37();
      return S;
    };
    const view37 = () => ({camera: {yaw: 0, s: 1, dist: 3.4, base: [0, 1]}, frame: null, places: [], project: () => ({x: 200, y: 150, depth: 3}),
                           unproject: (x, y) => [x * 0.01, y * 0.01, 0], placed: () => [0, 0, 0], draw() {}, close() {}, express() {}, poseActor() {}});
    const pe37 = (type, x, y, more = {}) => { const cv = q("#scCv"), r = cv.getBoundingClientRect(); cv.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, button: 0, pointerId: 1, pointerType: "mouse", clientX: r.left + x, clientY: r.top + y, ...more})); };
    const drag37 = (x0, y0, x1, y1, more = {}) => { pe37("pointerdown", x0, y0, more); pe37("pointermove", x1, y1, more); pe37("pointerup", x1, y1, more); };
    const tidy37 = async () => {
      const S = StudioScene.state;
      Object.assign(S, {view: null, items: [], actors: [], sel: [], lotSel: null, room: null, anim: false});
      Object.assign(S.scene, {items: [], sims: [], lot: null}); S.done.length = 0; S.undone = [];
      await closeScene();
    };
    const said37 = re => until(() => re.test(q("#toast")?.textContent || ""), "the message " + re);
    // (plan 202, 253) Scene with a real view on made-up shapes: a Sim with their arms out, a sofa behind and to one side
    const sc202 = async run => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const quads = list => ({pos: b64(new Float32Array(list.flatMap(([xa, xb, za, zb, y]) => [xa, y, za, xb, y, za, xb, y, zb, xa, y, zb]))), uv: b64(new Float32Array(list.length * 8)),
        tri: b64(new Uint16Array(list.flatMap((_, i) => [0, 1, 2, 0, 2, 3].map(n => 4 * i + n))))});
      const real = f3dTex; let cv = null, view = null;
      f3dTex = async () => ({w: 1, h: 1, rgba: new Uint8Array([255, 255, 255, 255])});
      try {
        const S = await sc37(["0000a001"]), box = q("#scCv").getBoundingClientRect();
        cv = document.body.appendChild(Object.assign(document.createElement("canvas"), {style: `position:fixed;left:0;top:0;width:${box.width}px;height:${box.height}px;opacity:0;pointer-events:none`}));
        const sofa = {body: {parts: [{mesh: quads([[-0.4, 0.4, 0, 0.8, 0]]), tex: "t"}]}};
        const a = S.actors[0], rec = S.scene.sims[0];
        Object.assign(rec.place, {x: 0, y: 0, z: 0, turn: 0}); rec.look = null;
        Object.assign(S.scene.items[0].place, {x: 0.8, y: -0.5});
        view = S3View(cv, [{face: quads([[-0.15, 0.15, 0, 1.7, 0], [-0.9, 0.9, 1.3, 1.4, 0]]), tex: "t"}, sofa], {size: [Math.round(box.width), Math.round(box.height)], backdrop: () => [[0, "#000"], [1, "#000"]], places: [rec.place, S.scene.items[0].place]});
        ok(view, "the view didn't start");
        await view.whole();
        S.view = view; a.slot = 0; a.rec = rec; Object.assign(S.items[0], {slot: 1, stage: sofa});
        const bone = (n, p, x, z) => [n, p, p + 1, 0, 0, 0, 1, x, 0, z];
        a.sk = S3.skeleton([bone("root_trans", -1, 0, 0), bone("pelvis", 0, 0, 0.95), bone("l_hand", 1, -0.9, 0.4), bone("r_hand", 1, 0.9, 0.4), bone("head", 1, 0, 0.7)]);
        Object.assign(S.scene.camera, {yaw: 0, pitch: 25, zoom: 1, lift: 0, pan: [0, 0]});
        view.draw(0, -25 * Math.PI / 180, 1, 0, [0, 0]);
        await run(S, rec, (p, k) => view.project(p, k));
      } finally { f3dTex = real; view?.close?.(); cv?.remove(); await tidy37(); }
    };
    await check("plan 202: in Scene, a click picks what's drawn there, not the Sim whose arms reach past it", async () => {
      await sc202(async (S, rec, at) => {
        const click = (p, k) => { S.sel = []; const c = at(p, k); drag37(c.x, c.y, c.x, c.y); return S.sel; };
        eq(click([0, 0, 0.4], 1), ["i0"], "the sofa beside the Sim");
        eq(click([0, 0, 0.9], 0), ["s0"], "the Sim");
        eq(click([-0.7, 0, 1.35], 0), ["s0"], "their arm");
        eq(click([-0.7, 0, 0.6], 0), [], "the empty floor under it");
      });
    });
    await check("plan 253: a Sim dragged by the waist stays under the pointer", async () => {
      await sc202(async (S, rec, at) => {
        const waist = [0, 0, 0.9], c = at(waist, 0);
        drag37(c.x, c.y, c.x + 60, c.y + 30);
        ok(rec.place.x || rec.place.y, "the Sim moved");
        S.view.places[0] = rec.place;
        const now = at(waist, 0), off = Math.hypot(now.x - c.x - 60, now.y - c.y - 30);
        ok(off < 2, `the waist is ${off.toFixed(1)} pixels from the pointer`);
        // (looking level at them: the point grabbed is at eye height, where a floor can't be followed; still a calm move)
        Object.assign(rec.place, {x: 0, y: 0}); S.scene.camera.pitch = 0; S.view.draw(0, 0, 1, 0, [0, 0]); S.view.places[0] = rec.place;
        const z = S.view.camera.cz, e = at([0, 0, z], 0);
        drag37(e.x, e.y, e.x + 40, e.y - 30);
        ok(Math.hypot(rec.place.x, rec.place.y) < 1.5, `a small drag moved them ${Math.hypot(rec.place.x, rec.place.y).toFixed(1)} m`);
      });
    });
    await check("E1: a Sim let go of over a seat sits on it, unless Alt is held; a taken seat isn't given twice", async () => {
      await sc202(async (S, rec) => {
        const a = S.actors[0], it = S.items[0], X = StudioScene;
        Object.assign(it, {use: "sit", slots: [[-0.2, 0, 0, 0], [0.2, 0, 0, 0]]});
        a.stage = {object_poses: [["o-sit", "Sitting", "sit"]]}; a.sim = a.sim || {guid: rec.guid, age: "Adult"};
        Object.assign(rec.place, {x: 0.95, y: -0.5}); S.sel = ["s0"];
        eq([X.seatUnder(0)?.item, X.seatUnder(0)?.slot, X.seatUnder(0)?.pk], [0, 1, "o-sit"], "the nearer seat, by where they stand");
        rec.place.x = -2; eq(X.seatUnder(0), null, "nothing under them out on the floor");
        rec.place.x = 0.8; S.scene.sims.push({guid: "x", place: {x: 0, y: 0}, seat: {item: 0, slot: 0}, stance: "o-sit"});
        eq(X.seatUnder(0)?.slot, 1, "the free seat when the other's taken");
        S.scene.sims.push({guid: "y", place: {x: 0, y: 0}, seat: {item: 0, slot: 1}, stance: "o-sit"});
        eq(X.seatUnder(0), null, "none when both are"); S.scene.sims.length = 1;
        ok(!X.dropSit(true), "Alt leaves them standing"); ok(!X.dropSit(false), "and no drag, nothing to sit");
        rec.locked = true; ok(!X.seatUnder(0) || !X.dropSit(false), "a locked Sim stays"); delete rec.locked;
      });
    });
    await check("sunken hot tubs: a Sim goes down into one and comes up again however they leave it", async () => {
      await sc202(async (S, rec) => {
        const a = S.actors[0], it = S.items[0], X = StudioScene, z = () => +(rec.place.z || 0).toFixed(3);
        a.stage = {object_poses: []}; a.sim = a.sim || {guid: rec.guid, age: "Adult"};
        Object.assign(it, {use: "tub", slots: [[0.5, 0.5, 0, 0]], stage: {...it.stage, sink: -0.911}});
        const sit = () => { rec.seat = {item: 0, slot: 0}; X.seatPlace(0, true); };
        sit(); eq(z(), -0.911, "down in it");
        X.unseat(0, true); eq([z(), rec.seat], [0, null], "dragged out of it: on the floor");
        it.rec.place.z = 0.5; sit(); eq(z(), -0.411, "one on a platform half a metre up"); X.unseat(0, true); eq(z(), 0.5, "and up on the platform");
        delete it.rec.place.z; sit(); rec.place.z = 0.2; X.unseat(0); eq(z(), 0.2, "raised by hand since: left there");
        {   // (1822) hidden with them in it, its floor stays open
          delete it.rec.place.z; const was = it.stage; it.stage = {...was, holes: [[0, 0, 0, 0, -1, -1, 1, 1]]}; sit();
          eq(X.kit.hiddenTubs().length, 0, "in sight: drawn as it is"); it.rec.hidden = true; eq(X.kit.hiddenTubs(), [[it.stage.holes, it.rec.place]], "hidden, with someone in it");
          X.unseat(0, true); eq(X.kit.hiddenTubs().length, 0, "hidden and empty"); it.rec.hidden = false; it.stage = was;
        }
        {   // (2213) moved on a sloping lot: on the highest ground under it, them with it; the floor above isn't under it
          const S0 = StudioScene.state, was = [S0.room, S0.scene.lot, it.stage, S0.view.places[90]], flat = [-10, -10, -1, 10, -10, 1, 10, 10, 1, -10, 10, -1], up = flat.map((v, n) => n % 3 === 2 ? v + 3 : v);
          const b64 = a => { let s = ""; for (const x of new Uint8Array(a.buffer)) s += String.fromCharCode(x); return btoa(s); }, mesh = (v, more) => ({mesh: {pos: b64(new Float32Array(v)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3])), ...more}});
          try {
            S0.room = {slot: 90, stage: {body: {parts: [mesh(flat, {ground: true}), mesh(up, {floor: true})]}}}; S0.scene.lot = {id: 1}; S0.view.places[90] = {x: 0, y: 0, turn: 0};
            it.stage = {...it.stage, holes: [[0, 0, 0, 0, -0.5, -0.5, 2.5, 2.5, 0.42]]}; Object.assign(it.rec.place, {x: 0, y: 0, turn: 0}); delete it.rec.place.z; sit();
            X.kit.bedTub(0); eq([it.rec.place.z, z()], [0.25, -0.661], "up on the highest of it"); it.rec.place.x = -4; X.kit.bedTub(0); eq([it.rec.place.z, z()], [-0.15, -1.061], "and down again");
            it.rec.place.turn = Math.PI / 2; X.kit.bedTub(0); eq(it.rec.place.z, -0.35, "turned"); it.rec.place.z = 2.8; X.kit.bedTub(0); eq(it.rec.place.z, 2.65, "upstairs, on that floor");
            S0.view.places[90] = {x: 1, y: 0, turn: Math.PI}; Object.assign(it.rec.place, {x: 1, y: 0, turn: 0, z: 0}); X.kit.bedTub(0); eq(it.rec.place.z, 0.05, "a lot that's turned and moved");
            // (2255) past the upper floor's edge and back in one drag; (2264) lowered where the ground is below 0
            const wide = flat.map((v, n) => n % 3 ? v : v * 3), high = up.map((v, n) => n % 3 === 0 && v > 0 ? 3 : v);
            S0.room = {slot: 90, stage: {body: {parts: [mesh(wide, {ground: true}), mesh(high, {floor: true})]}}}; S0.view.places[90] = {x: 0, y: 0, turn: 0}; Object.assign(it.rec.place, {x: -3, y: 0, turn: 0, z: 2.8}); sit();
            X.kit.bedTub(0); const top = it.rec.place.z; ok(top > 2, "on the upper floor"); S.sel = ["i0"];
            X.kit.dragStart(["items", "s0"], "test"); it.rec.place.x = 6; X.kit.bedTub(0); ok(it.rec.place.z < 1, "past its edge: on the ground"); it.rec.place.x = -3; X.kit.bedTub(0); eq(it.rec.place.z, top, "and back up on it"); X.kit.dragEnd(); S.sel = [];
            it.rec.place.z = -0.4; rec.place.z = -1.311; S.sel = ["i0"]; X.kit.raiseSel(false, false); X.kit.dragEnd(); eq([it.rec.place.z, z()], [-0.4, -1.311], "lowered below 0: it stays"); X.kit.raiseSel(true, false); X.kit.dragEnd(); ok(it.rec.place.z > -0.4 && Math.abs(it.rec.place.z - 0.911 - z()) < 0.002, "raised: with them in it"); S.sel = [];
            // (2275) and back down to where it lay
            delete it.rec.place.z; Object.assign(it.rec.place, {x: -6, y: 0}); S0.view.places[90].z = -0.5; X.kit.bedTub(0);
            const low = it.rec.place.z; ok(low < -0.4, "ground below 0"); S.sel = ["i0"]; X.kit.raiseSel(true, false); X.kit.dragEnd(); ok(it.rec.place.z > low, "raised"); for (let n = 0; n < 3; n++) { X.kit.raiseSel(false, false); X.kit.dragEnd(); }
            eq(it.rec.place.z, low, "and down on that ground again, no lower"); S.sel = []; S0.view.places[90].z = 0;
            // (2276) let go past the edge of the floor stood on, then dragged back: up on it, not under it. (2265) a floor that only just reaches over it isn't under it; an old scene's lies on its ground as it opens
            const deep = wide.map((v, n) => n % 3 === 2 ? v - 3 : v), stood = high.map((v, n) => n % 3 === 2 ? 0 : v), under = [mesh(deep, {ground: true}), mesh(stood, {floor: true})];
            S0.room = {slot: 90, stage: {body: {parts: under}}}; S.sel = ["i0"];
            const drag = (...xs) => { X.kit.dragStart(["items"], "test"); for (const x of xs) X.kit.moveBy(x - it.rec.place.x, 0); X.kit.dragEnd(); return it.rec.place.z || 0; }, set = (x, z) => Object.assign(it.rec.place, {x, y: 0, z});
            set(-3, 0); const lawn = drag(6); ok(lawn < -2, "past the edge: down on the ground"); ok(drag(5) < -2, "along the ground"); eq(drag(-3), 0, "dragged back in: on the floor it was dropped off");
            ok(drag(6) < -2, "off it once more"); eq(drag(-3, 6, -3), 0, "in, out and in again in one drag"); drag(6); X.kit.raiseSel(true, false); X.kit.dragEnd(); ok(drag(-3) < -2, "forgotten once it's raised by hand");
            // (2295) kept through Undo, a drag let go with Esc, another choice of where to stand and back, and being let go on paving
            set(-3, 0); drag(6); const low2 = X.kit.take("items"); eq(drag(-3), 0, "back up"); X.kit.put("items", low2); ok(it.rec.place.z < -2, "put back, as Undo and Esc do: down again"); eq(drag(-3), 0, "and it still knows its floor");
            drag(6); await X.kit.change(["bg"], () => { S.scene.lot = {id: 1, where: "back"}; }); await X.kit.change(["bg"], () => { S.scene.lot = {id: 1}; }); eq(drag(-3), 0, "another place to stand, and back");
            const paved = deep.map((v, n) => n % 3 === 0 ? v / 2 + 6 : n % 3 === 2 ? v + 0.05 : v); under.push(mesh(paved, {floor: true})); S0.room = {slot: 90, stage: {body: {parts: under}}};
            drag(6); ok(it.rec.place.z < -2, "on the paving"); eq(drag(-3), 0, "off the paving: up on its floor"); ok(!("off" in X.kit.sceneDoc().items[0].place), "not in what's saved"); under.pop();
            set(6, lawn);
            // (2281, 2290, 2291) one that was always on the lawn stays there, under a balcony or a bridge
            set(6, lawn); ok(Math.max(drag(1), drag(-3), drag(6)) < -2, "never off a floor: on the ground all along");
            // (2294) a house on a raised base: ground closed in under its floor isn't somewhere to lie; the open ground under something higher is
            for (const [up, want] of [[1.4, true], [1.6, false]]) {
              S0.room = {slot: 90, stage: {body: {parts: [mesh(wide.map((v, n) => n % 3 === 2 ? 0 : v), {ground: true}), mesh(high.map((v, n) => n % 3 === 2 ? up : v), {floor: true})]}}}; set(6, 0);
              const z = drag(-3); ok(Math.abs(z - (want ? up : 0)) < 0.05, `a floor ${up} m up: at ${z}`);
            }
            S.sel = [];
            const wall = wide.map((v, n) => n % 3 === 2 ? -0.2 : v), house = high.map((v, n) => n % 3 === 2 ? 0.5 : v); S0.room = {slot: 90, stage: {body: {parts: [mesh(wall, {ground: true}), mesh(house, {floor: true})]}}};
            delete it.rec.place.z; it.rec.place.x = 2.9; X.kit.bedTub(0); eq(it.rec.place.z, -0.2, "half a metre into the wall: still on the ground"); it.rec.place.x = 0; X.kit.bedTub(0); eq(it.rec.place.z, 0.5, "in the house: on its floor");
            it.rec.place.x = 6; delete it.rec.place.z; X.kit.bedOpened(); eq(it.rec.place.z, -0.2, "a scene from before: on the ground as it opens"); it.rec.place.z = 0.3; X.kit.bedOpened(); eq(it.rec.place.z, 0.3, "one put at a height keeps it");
            // (2259) the lot gone: on the scene's own floor, one step of Undo
            it.rec.place.z = 0.47; rec.place.z = -0.441; const steps = S.done.length; await X.kit.change(["bg"], () => { S.scene.lot = null; });
            eq([it.rec.place.z || 0, z(), S.done.length, S.done.at(-1).parts], [0, -0.911, steps + 1, ["bg", "items", "s0"]], "no lot: down on the floor");
          } finally { [S0.room, S0.scene.lot, it.stage] = was; if (was[3]) S0.view.places[90] = was[3]; else delete S0.view.places[90]; X.unseat(0, true); Object.assign(it.rec.place, {x: 0, y: 0, turn: 0}); delete it.rec.place.z; delete rec.place.z; }
        }
        {   // (1944) stood up out of it: on the floor beside it, facing away, not on its water
          sit(); const {x: sx, y: sy} = rec.place; X.kit.offSeat(0); const b = X.kit.pieceBox(it.stage), p = it.rec.place;
          eq([z(), rec.seat], [0, null], "out of it, on the floor");
          const {x, y, turn} = rec.place; ok(x < p.x + b.x0 || x > p.x + b.x1 || y < p.y + b.y0 || y > p.y + b.y1, "beside it"); ok(-Math.sin(turn) * (sx - x) + Math.cos(turn) * (sy - y) < 0, "facing away from it");
          // (2002) and not where somebody stands
          S.scene.sims.push({guid: "x", place: {x, y}, stance: ""}); sit(); X.kit.offSeat(0);
          ok(Math.hypot(rec.place.x - x, rec.place.y - y) >= 0.5, "clear of somebody standing there"); S.scene.sims.length = 1;
          // (9.13) nowhere clear round it: they're told
          qa("#toast .toast").forEach(t => t.remove()); sit(); X.kit.offSeat(0); ok(!/no clear place/.test(q("#toast").textContent), "nothing said with room");
          for (let gx = -2; gx < 3; gx += 0.4) for (let gy = -2; gy < 3; gy += 0.4) S.scene.sims.push({guid: "x", place: {x: p.x + gx, y: p.y + gy}, stance: ""});
          sit(); X.kit.offSeat(0); ok(/There's no clear place beside/.test(q("#toast").textContent), "said: " + q("#toast").textContent); S.scene.sims.length = 1; qa("#toast .toast").forEach(t => t.remove());
        }
        it.stage = {...it.stage, sink: undefined}; sit(); eq(z(), 0, "a raised tub: on the floor, as its soaks lift them");
        // another style of it, with them still in it: down into a sunken one and up into a raised one, a step of Undo each way
        const realApi = window.api, plain = {body: it.stage.body, use: "tub", slots: it.slots, label: "Hot tub"}, seen = [];
        window.api = async (p, b) => /\/object\/hottub\.json/.test(p) ? (seen.push(p), /model=hottubsunken/.test(p) ? {...plain, model: "hottubsunken", sink: -0.911, holes: [[0, 0, 0, 0, -0.49, -0.49, 2.49, 2.49]]} : {...plain, model: "hottubraisedvalue"}) : realApi(p, b);
        const now = () => +(S.scene.sims[0].place.z || 0).toFixed(3), step = async (k, z0, why) => { await until(() => q("#" + k) && !q("#" + k).disabled, k); q("#" + k).click(); await until(() => now() === z0, `${why}, not at ${now()}`); };   // (put back: another record of them)
        const settled = async (p, z0, why) => { await p; eq([S.err, z(), rec.seat?.item, rec.seat?.slot], ["", z0, 0, 0], why); };
        try {
          it.key = it.rec.key = "hottub"; it.rec.model = "hottubraisedvalue"; delete rec.place.z; S.done = []; S.undone = [];
          await settled(X.setModel(0, "hottubsunken"), -0.911, "raised to sunken: down in the water");
          eq(S.done.length, 1, "one step of Undo");
          await settled(X.setModel(0, "hottubraisedvalue"), 0, "sunken to raised: up again");
          rec.place.z = 0.1; await settled(X.setModel(0, "hottubsunken"), -0.811, "raised a little by hand: that's kept");
          await settled(X.setModel(0, "hottubraisedvalue"), 0.1, "both ways");
          X.kit.sideAndTop(); await step("scUndo", -0.811, "Undo: back down in the sunken one"); await step("scUndo", 0.1, "Undo again: up in the raised one"); await step("scRedo", -0.811, "Redo: down again");
          // (1941) onto a new piece from a sunken tub: the piece on the floor; (1943) and one added by itself clear of what's there
          await until(() => S.items[0].stage?.sink && !S.held, "the sunken one back"); const r1 = S.scene.sims[0]; r1.place.z = -0.911; await X.kit.addAndSit(0, "hottub", "u-relax", "hottubraisedvalue");
          eq([+(S.scene.items.at(-1).place.z || 0).toFixed(3), S.scene.items.length], [0, 2], "a new piece from a sunken tub: on the floor");
          const third = await X.kit.newClear("hottub", "hottubraisedvalue"), at = it => { const b = X.kit.pieceBox(it.stage), p = it.rec.place; return [p.x + b.x0, p.x + b.x1, p.y + b.y0, p.y + b.y1]; }, C = at(third);
          ok(S.items.slice(0, -1).every(o => { const O = at(o); return Math.abs(o.rec.place.turn || 0) > 0.01 || C[0] >= O[1] - 0.01 || C[1] <= O[0] + 0.01 || C[2] >= O[3] - 0.01 || C[3] <= O[2] + 0.01; }), "one added by itself is clear of the others");
        } finally { window.api = realApi; rec.seat = null; delete rec.place.z; }
      });
    });
    await check("furniture moves with who's on it: a seat's cushions go down, in time as they bounce, and a tub's water bubbles while someone's in it", async () => {
      await sc202(async (S, rec) => {
        const a = S.actors[0], it = S.items[0], X = StudioScene, realApi = window.api, view = S.view, was = {...it, stage: it.stage}, slot = it.slot;
        const told = [], ex = view.express, last = () => told.at(-1), moves = {fps: 30, bounce: {seats: [[1, 0.5, 0, 0.5], [0, 0, 0, 0], [0, 0, 0, 0]], still: 0.25}, water: {names: ["ripple1"], rows: [[0], [0.4], [0.8], [0.4]]}};
        let asked = 0;
        window.api = async (p, b) => /piecemoves/.test(p) ? (asked++, moves) : realApi(p, b);
        view.express = (w, k) => { if (k === slot) told.push(w); return ex(w, k); };
        X.kit.heldFollow(view, () => undefined, x => x.slot);   // (as Scene's own view, a saved picture's and a video's are joined)
        const paint = () => view.draw(0, 0, 1, 0, [0, 0]);
        try {
          a.stage = {object_poses: []}; a.sim = a.sim || {guid: rec.guid, age: "Adult"};
          Object.assign(it, {use: "sit", slots: [[0, 0, 0, 0], [0.8, 0, 0, 0], [1.6, 0, 0, 0]], stage: {...it.stage, dents: ["slot_0_indent", "slot_1_indent", "slot_2_indent"]}});
          rec.seat = null; paint(); eq(told, [], "nobody on it: left as it's drawn");
          rec.seat = {item: 0, slot: 1}; rec.stance = "o-sit"; paint(); eq(last(), {slot_1_indent: 1}, "down under them"); paint(); eq(told.length, 1, "and not put on again for every picture");
          rec.hidden = true; paint(); eq(last(), {}, "hidden: up again"); rec.hidden = false;
          {   // (1947) on the timeline the cushion goes with the pose at that moment, not with the seat they have when it stops
            const sk0 = a.sk, place = {...rec.place}, b = (n, p, x, z) => [n, p, p + 1, 0, 0, 0, 1, x, 0, z], legs = z => S3.skeleton([b("root_trans", -1, 0, 0), b("pelvis", 0, 0, z), ...["l", "r"].flatMap((s, n) => [b(s + "_thigh", 1, 0, 0), b(s + "_calf", 2 + 3 * n, z > 0.7 ? 0 : 0.45, z > 0.7 ? -0.45 : 0), b(s + "_foot", 3 + 3 * n, 0, -0.45)])]);
            Object.assign(rec.place, {x: it.rec.place.x + 0.8, y: it.rec.place.y}); rec.keys = [{}]; S.anim = {};
            try {
              a.sk = legs(0.45); paint(); eq(last(), {slot_1_indent: 1}, "sitting then: down"); a.sk = legs(0.95); paint(); eq(last(), {}, "on their feet: up, though the seat is theirs");
              rec.seat = null; a.sk = legs(0.45); paint(); eq(last(), {slot_1_indent: 1}, "sitting then, on their feet when it stops: down");
              rec.place.x += 3; paint(); eq(last(), {}, "sitting somewhere else: up");
            } finally { a.sk = sk0; delete rec.keys; S.anim = null; Object.assign(rec.place, place); rec.seat = {item: 0, slot: 1}; }
          }
          {   // a Sim made from a photo, who has no record in the game
            const sim = a.sim, guid = rec.guid; rec.photo = "p1"; delete rec.guid; a.sim = null;
            try { paint(); eq(last(), {slot_1_indent: 1}, "a photo Sim: down under them too"); } finally { a.sim = sim; rec.guid = guid; delete rec.photo; }
          }
          rec.seat = {item: 0, slot: 0}; rec.stance = "u-bounce"; paint(); await until(() => asked, "how they move, asked for once it's needed"); await until(() => { paint(); return last().slot_0_indent === 0.25; }, "bouncing, held: as in that pose");
          S.playing = {who: [a], raf: 0, move: {key: "seat:u-bounce", i: 0, at: new Map([[0, 200]]), len: new Map([[0, 800]])}};   // (a loop longer than the cushion's own: a child's)
          paint(); eq(last(), {slot_0_indent: 0.5}, "a quarter of the way through theirs, a quarter through its own"); S.playing.move.at.set(0, 500); paint(); eq(last(), {slot_0_indent: 0.25}, "between two of its frames"); S.playing = null;
          rec.stance = "u-lounge"; const bone = (n, p, x, y) => [n, p, p + 1, 0, 0, 0, 1, x, y, 0]; a.sk = S3.skeleton([bone("root_trans", -1, 0, 0), bone("l_foot", 0, 0.9, 0)]); Object.assign(rec.place, {x: it.rec.place.x + 0.8, y: it.rec.place.y, turn: it.rec.place.turn || 0}); rec.seat.slot = 1;
          paint(); eq(last(), {slot_1_indent: 1, slot_2_indent: 1}, "lying along it: the place their feet are over too");
          a.sk = S3.skeleton([bone("root_trans", -1, 0, 0), bone("l_foot", 0, -0.9, 0)]); paint(); eq(last(), {slot_1_indent: 1, slot_0_indent: 1}, "the other way: the other one");
          // a hot tub
          Object.assign(it, {use: "tub", stage: {...it.stage, dents: undefined, ripples: true}}); rec.stance = "u-tubsoak"; view.clock = 1 / 30; paint(); eq([last(), view.used.has(slot)], [{ripple1: 0.4}, true], "its water moved, at the video's own time, and bubbling");
          view.clock = 2.5 / 30; paint(); eq(Math.round(last().ripple1 * 100), 60, "smoothly"); view.clock = null;
          let n = 0; const d0 = view.draw; view.draw = function (...x) { n++; return d0.apply(this, x); }; X.kit.draw(); await until(() => n > 3, "drawn again and again while they're in it");
          const realMedia = window.matchMedia; window.matchMedia = m => /reduced-motion/.test(m) ? {matches: true} : realMedia.call(window, m);
          try { await sleep(120); n = 0; await sleep(200); eq(n, 0, "Windows set to show less movement: still"); ok(view.used.has(slot), "though bubbling"); } finally { window.matchMedia = realMedia; }
          X.kit.draw(); await until(() => n > 3, "moving again");
          rec.seat = null; paint(); eq([last(), view.used.has(slot)], [{}, false], "still again once they're out"); await sleep(120); n = 0; await sleep(200); eq(n, 0, "and not drawn for nothing"); view.draw = d0;
        } finally { S.playing = null; window.api = realApi; view.express = ex; view.clock = null; Object.assign(it, was); rec.seat = null; }
      });
    });
    await check("1492: a Sim with a movement made on their feet, put on a seat, loses the movement and is told; one made sitting stays", async () => {
      await sc202(async (S, rec) => {
        const a = S.actors[0], it = S.items[0], X = StudioScene, bone = (n, p, x, z, y = 0) => [n, p, p + 1, 0, 0, 0, 1, x, y, z];
        a.sim = a.sim || {guid: rec.guid, first: "Ann", age: "Adult"}; Object.assign(it, {use: "sit", slots: [[0, 0, 0, 0]]});
        const legs = (knee, foot) => S3.skeleton([bone("root_trans", -1, 0, 0), bone("pelvis", 0, 0, knee ? 0.5 : 0.95), ...["l", "r"].flatMap((s, n) => [bone(s + "_thigh", 1, n ? 0.1 : -0.1, 0), bone(s + "_calf", 2 + 3 * n, 0, ...knee || [-0.45]), bone(s + "_foot", 3 + 3 * n, 0, ...foot || [-0.45])])]);
        const copy = () => ({bones: [], q: [], lift: [0, 0, 0, 0, 0, 0], turn: [0, 0, 0, 0, 0, 0], fps: 5, at: 0});
        const put = sk => { a.sk = sk; a.start0 = null; rec.motion = copy(); rec.seat = {item: 0, slot: 0}; X.moveOff(0); };
        put(legs()); eq([rec.motion, /copied movement is done standing/.test(q("#toast").textContent)], [null, true], "off, and said");
        put(legs([0, -0.45], [-0.45, 0])); ok(rec.motion, "one made sitting stays");
        a.sk = legs(); rec.seat = {item: 0, slot: 0}; it.use = "easel"; X.moveOff(0); ok(rec.motion, "and at an easel they're on their feet anyway");
        it.use = "piano"; X.moveOff(0); ok(!rec.motion, "1532: at a piano they're seated, so it's off");
        // (1513) of several copied movements only the one done standing goes: told apart by their hips, up as the Sim's own or down at a chair's
        const low = {...copy(), at: 3, bones: ["pelvis"], lift: [-0.45, -0.45, -0.45, -0.45, -0.45, -0.45]};
        rec.motion = copy(); rec.more = [low]; it.use = "sit"; const kinds = [rec.motion, low].map(m => X.standsIn(a, m));
        X.moveOff(0); eq([rec.motion?.at, rec.more], kinds[1] ? [undefined, undefined] : [3, undefined], "the seated one stays: " + kinds);
        rec.motion = null; delete rec.more; rec.seat = null;
      });
    });
    await check("1455, 1366: Make it loop brings the music and lights forward with a movement that starts late, says when it can't, and when it loops already", async () => {
      await sc202(async (S, rec) => {
        const n = 121, F = [...Array(n).keys()], q = f => [0, 0, Math.sin(0.2 * Math.sin(2 * Math.PI * f / 60)), Math.cos(0.2 * Math.sin(2 * Math.PI * f / 60))].map(v => Math.round(v * 1e4));
        const copy = at => ({at, fps: 15, bones: ["pelvis"], q: F.flatMap(q), lift: F.map(() => 0), turn: F.map(() => 0)}), last = () => [...qa("#toast .toast")].pop().dataset.msg;
        S.actors[0].sim = S.actors[0].sim || {guid: rec.guid, first: "Ann", age: "Adult"};
        rec.motion = copy(2); S.scene.music = {src: "game:made_up:00000001", at: 2.5, vol: 0.8, name: "Song"}; S.scene.lighttrack = {at: 2, fps: 15, v: Array(9).fill(0.5)};
        await StudioScene.makeLoop(0);
        const now = StudioScene.state.scene, r = now.sims[0];
        eq([r.motion.at, now.music.at, now.lighttrack.at, now.timeline.loop, /^It now loops/.test(last()), /started before/.test(last())], [0, 0.5, 0, true, true, false], "looped, with the music and lights still where they were in it: " + last());
        await StudioScene.makeLoop(0); eq(last(), "It already loops.", "a second press"); eq(now.sims[0].motion.at, 0, "changes nothing");
        r.motion = copy(2); now.music = {...now.music, at: 0}; now.lighttrack = null; now.timeline.loop = false;
        await StudioScene.makeLoop(0);
        eq([StudioScene.state.scene.music.at, / The music started before they did, so may not fit as before\./.test(last())], [0, true], "music going already can't come forward: " + last());
        Object.assign(StudioScene.state.scene, {music: null, lighttrack: null}); StudioScene.state.scene.timeline.loop = false; StudioScene.stopPlay();
      });
    });
    await check("1402: a dance chosen for a Sim on a seat offers to stand them up", async () => {
      await sc202(async (S, rec) => {
        const a = S.actors[0]; a.sim = {...(a.sim || {}), guid: rec.guid, first: "Ann", age: "Adult"};
        rec.seat = {item: 0, slot: 0}; S.sel = ["s0"];
        await StudioScene.gameDance();
        const t = [...qa("#toast .toast")].pop(); eq([/on a seat, and dances are done standing/.test(t.dataset.msg), t.querySelector(".toast-act")?.textContent, !!rec.seat], [true, "Stand them up", true], "said, with the way to do it: " + t.dataset.msg);
        rec.seat = null; t.remove();
      });
    });
    await check("E5: a moment kept puts every bone where the animation had it", async () => {
      const bone = (n, p, x, z) => [n, p, n === "loose" ? -1 : p + 1, 0, 0, 0, 1, x, 0, z];
      const sk = S3.skeleton([bone("root_trans", -1, 0, 0), bone("pelvis", 0, 0, 0.95), bone("loose", 1, 0.1, 0.1), bone("head", 1, 0, 0.7)]), W0 = S3.world(sk);
      const h = Math.SQRT1_2, bones = []; for (const [i, b] of W0.entries()) if (sk.num[i] >= 0) bones[sk.num[i]] = {q: [0, 0, h, h], t: [b.t[1] + 0.5, b.t[0], b.t[2] + 0.2]};
      const got = S3.world(StudioScene.poseFrom(sk, bones));
      for (const [i, n] of sk.num.entries()) if (n >= 0) for (let k = 0; k < 3; k++) ok(Math.abs(got[i].t[k] - bones[n].t[k]) < 1e-6, `bone ${i} at ${got[i].t}, not ${bones[n].t}`);
      eq(S3.world(sk).map(b => b.t), W0.map(b => b.t), "the pose it's made from isn't changed");
    });
    await check("E2: arms put as the game has them for a held thing, on the hand chosen, and put back when it's let go", async () => {
      const bone = (n, p, x, z) => [n, p, p + 1, 0, 0, 0, 1, x, 0, z];
      const sk = S3.skeleton([bone("root_trans", -1, 0, 0), bone("l_upperarm", 0, 0.2, 1.4), bone("r_upperarm", 0, -0.2, 1.4)]), a = {sk, start0: S3.copySk(sk)}, s = Math.sin(0.3), c = Math.cos(0.3);
      const got = {side: "r", q: {r_upperarm: [0, s, 0, c]}}, at = n => a.sk.q[a.sk.at[n]].map(v => +v.toFixed(4) + 0);
      StudioScene.holdArms(a, got, "r", true); eq(at("r_upperarm"), [0, +s.toFixed(4), 0, +c.toFixed(4)], "the right arm"); eq(at("l_upperarm"), [0, 0, 0, 1], "the left untouched");
      StudioScene.holdArms(a, got, "r", false); eq(at("r_upperarm"), [0, 0, 0, 1], "and back");
      StudioScene.holdArms(a, got, "l", true); eq(at("l_upperarm"), [0, -+s.toFixed(4), 0, +c.toFixed(4)], "mirrored on the left"); eq(at("r_upperarm"), [0, 0, 0, 1], "with the right as it was");
      a.sk.q[a.sk.at.l_upperarm] = [h1(), 0, 0, h1()]; StudioScene.holdArms(a, got, "l", false); eq(at("l_upperarm")[0], +h1().toFixed(4), "an arm posed by hand since is left");
      // (1362) arms posed by hand before it was held are as they were once it's let go
      a.sk.q[a.sk.at.r_upperarm] = [h1(), 0, 0, h1()]; StudioScene.holdArms(a, got, "r", true); StudioScene.holdArms(a, got, "r", false); eq(at("r_upperarm")[0], +h1().toFixed(4), "the pose from before comes back");
      function h1() { return Math.SQRT1_2; }
    });
    await check("E11: a list chosen from by picture: Find narrows it, a click chooses, and what's chosen is marked", async () => {
      const box = document.body.appendChild(document.createElement("div")); let now = "k1";
      try {
        StudioScene.picGrid(box, {rows: Array.from({length: 14}, (_, i) => ["k" + i, i === 3 ? "Oak floor" : "Stone " + i]), what: "a floor", now: () => now, pic: () => "", pick: k => { now = k; }});
        eq([...box.querySelectorAll(".on")].map(b => b.dataset.scPic), ["k1"], "the one chosen is marked");
        const f = box.querySelector("input[type=search]"); ok(f.getAttribute("aria-label") === "Find a floor", "Find says what it finds");
        f.value = "oak"; f.dispatchEvent(new Event("input", {bubbles: true}));
        const seen = [...box.querySelectorAll("li:not([hidden])")]; eq(seen.length, 1, "only the match"); seen[0].querySelector("button").click(); await sleep(20);
        eq([now, box.querySelector(".on").dataset.scPic], ["k3", "k3"], "chosen and marked");
        f.value = "zebra"; f.dispatchEvent(new Event("input", {bubbles: true})); ok(!box.querySelector("p.hint").hidden, "says when nothing matches");
      } finally { box.remove(); }
    });
    await check("8.37 controls: a click that wobbles a pixel or two on a piece in Scene doesn't move it", async () => {
      try {
        const S = await sc37(), p = S.scene.items[0].place;
        drag37(200, 150, 202, 151);
        eq(S.sel, ["i0"], "the click selects the piece");
        eq([p.x, p.y, S.done.length], [0, 0, 0], "a 2-pixel wobble moves nothing and adds no step of Undo");
        drag37(200, 150, 230, 150);
        ok(p.x !== 0 || p.y !== 0, "a real drag still moves it");
        eq(S.done.length, 1, "as one step of Undo");
      } finally { await tidy37(); }
    });
    await check("8.37 controls: a sideways scroll doesn't zoom Scene, and a trackpad's small scrolls zoom a little", async () => {
      try {
        const S = await sc37(), z = () => S.scene.camera.zoom, cv = q("#scCv"), r = cv.getBoundingClientRect();
        const wheel = (dx, dy) => cv.dispatchEvent(new WheelEvent("wheel", {bubbles: true, cancelable: true, deltaX: dx, deltaY: dy, clientX: r.left + 100, clientY: r.top + 100}));
        wheel(40, 0); eq(z(), 1, "a sideways scroll leaves the zoom");
        wheel(-4, 0.5); eq(z(), 1, "a mostly sideways one too");
        wheel(0, -4); ok(z() > 1 && z() < 1.01, `a small scroll zooms a little: ${z()}`);
        const z1 = z(); wheel(0, -500); ok(z() / z1 > 1.09 && z() / z1 < 1.11, `a big one about 10%, no more: ${z() / z1}`);
      } finally { await tidy37(); }
    });
    await check("8.37 controls: right-drag slides Scene's view; Ctrl+drag on empty floor selects inside a box (items 45, 46)", async () => {
      try {
        const S = await sc37(), pan0 = [...S.scene.camera.pan];
        drag37(40, 40, 80, 60, {button: 2});
        ok(S.scene.camera.pan[0] !== pan0[0] || S.scene.camera.pan[1] !== pan0[1], "the view slid");
        eq(S.sel, [], "nothing selected");
        ok(q("#scCtx").hidden, "a right-drag opens no menu");
        drag37(40, 40, 60, 60, {ctrlKey: true});
        eq(S.sel, [], "a box round nothing selects nothing");
        drag37(150, 100, 260, 200, {ctrlKey: true});
        eq(S.sel, ["i0"], "a box round the piece selects it");
        ok(q("#scBox").hidden, "and the box goes");
        S.sel = [];
        drag37(200, 150, 200, 150, {ctrlKey: true});
        eq(S.sel, ["i0"], "Ctrl+click on the piece adds it to the selection");
        drag37(200, 150, 200, 150, {shiftKey: true});
        eq(S.sel, [], "Shift+click still does too (and takes it off again)");
      } finally { await tidy37(); }
    });
    await check("8.37 editing: the keys nudge, turn and raise what's selected, one step of Undo a run (item 45)", async () => {
      try {
        const S = await sc37(), p = S.scene.items[0].place;
        let cv = q("#scCv");
        drag37(200, 150, 200, 150);
        eq(S.sel, ["i0"], "selected");
        ok(q("#scSelMarks i"), "with an outline (item 44)");
        cv.focus();
        key("ArrowRight", cv); key("ArrowRight", cv);
        ok(Math.abs(Math.hypot(p.x, p.y) - 0.2) < 1e-6, `two nudges of 10 cm: ${p.x}, ${p.y}`);
        key("ArrowUp", cv, {shiftKey: true});
        key("r", cv);
        ok(Math.abs(p.turn - Math.PI / 4) < 1e-6, "R turns it 45°");
        key("PageUp", cv); key("PageUp", cv, {shiftKey: true});
        ok(Math.abs(p.z - 0.06) < 1e-6, `Page Up raises it 5 cm, Shift 1 cm: ${p.z}`);
        await until(() => S.done.length === 1, "the run kept as one step", 3000);
        // (Undo and Redo draw the picture afresh, on a new canvas: the stand-in again each time)
        const again = async k => {
          const was = document.activeElement?.id;
          key(k, q("#scCv"), {ctrlKey: true}); await sleep(250);
          eq(document.activeElement?.id, was, "the keyboard stays on the picture");
          S.view = view37(); S.items[0].slot = 0;
        };
        await again("z");
        eq([p.x, p.y, p.turn || 0, p.z || 0], [0, 0, 0, 0], "Ctrl+Z undoes the whole run");
        await again("y");
        ok(Math.abs(p.z - 0.06) < 1e-6 && Math.abs(p.turn - Math.PI / 4) < 1e-6, "and Ctrl+Y puts it back");
        cv = q("#scCv");
        key("PageDown", cv); key("PageDown", cv); key("PageDown", cv);
        ok(!p.z, "and never below the floor");
        await until(() => S.done.length === 2, "the run kept as one step", 3000);
        await again("z"); await again("z");
        eq([p.x, p.y, p.turn || 0, p.z || 0], [0, 0, 0, 0], "which Ctrl+Z undoes all of");
        cv = q("#scCv");
        S.sel = [];
        key("a", cv, {ctrlKey: true});
        eq(S.sel, ["i0"], "Ctrl+A selects everything");
        // (the right-click menu, at the piece: its actions; on empty floor: Select all)
        drag37(200, 150, 200, 150, {button: 2});
        await until(() => !q("#scCtx").hidden, "the right-click menu");
        ok(q("#scCtx [data-sc-edit=turn]") && q("#scCtx [data-sc-edit=remove]") && q("#scCtx [data-sc-edit=dup]"), "Turn, Copy and Remove for a piece");
        q("#scCtx [data-sc-edit=turn]").click();
        ok(q("#scCtx").hidden && Math.abs(p.turn - Math.PI / 4) < 1e-6, "Turn from the menu turns it, and the menu closes");
        drag37(40, 40, 40, 40, {button: 2});
        await until(() => !q("#scCtx").hidden, "the menu on empty floor");
        ok(q("#scCtx [data-sc-edit=all]"), "Select all on empty floor");
        key("Escape", q("#scCtx button"));
        ok(q("#scCtx").hidden, "Esc closes it");
      } finally { await tidy37(); }
    });
    await check("8.37 controls: Esc during a drag in Scene puts it back; Ctrl+Z waits until it's let go", async () => {
      try {
        const S = await sc37(), p = S.scene.items[0].place;
        pe37("pointerdown", 200, 150); pe37("pointermove", 230, 150);
        ok(p.x !== 0 || p.y !== 0, "moving");
        key("Escape", q("#scCv")); await sleep(80);
        eq([p.x, p.y], [0, 0], "Esc puts it back");
        pe37("pointermove", 260, 150); pe37("pointerup", 260, 150);
        eq([p.x, p.y, S.done.length], [0, 0, 0], "the rest of the drag moves nothing and keeps no step");
        ok(sceneOpen(), "Scene stays open"); eq(S.sel, ["i0"], "and the piece stays selected");
        await sleep(250); S.view = view37(); S.items[0].slot = 0;   // (the stand-in again: putting the drag back drew the picture afresh)
        pe37("pointerdown", 200, 150); pe37("pointermove", 230, 150);
        ok(p.x !== 0 || p.y !== 0, "moving again");
        key("z", q("#scCv"), {ctrlKey: true}); await sleep(80);
        pe37("pointermove", 260, 150); pe37("pointerup", 260, 150);
        eq(S.done.length, 1, "Ctrl+Z mid-drag leaves the whole drag as one step");
        key("z", q("#scCv"), {ctrlKey: true}); await sleep(120);
        eq([p.x, p.y], [0, 0], "which Ctrl+Z then undoes all of");
      } finally { await tidy37(); }
    });
    await check("8.37 controls: a drag in Scene still ends when its canvas is drawn again, and a resize waits for it", async () => {
      try {
        const S = await sc37(), cv0 = q("#scCv");
        pe37("pointerdown", 200, 150); pe37("pointermove", 230, 150);
        S.viewKey = "stale"; window.dispatchEvent(new Event("resize")); await sleep(350);
        ok(q("#scCv") === cv0, "the picture isn't made again mid-drag");
        document.body.dispatchEvent(new PointerEvent("pointerup", {bubbles: true, pointerId: 1}));   // (let go over something else)
        eq(S.done.length, 1, "letting go anywhere ends the drag as one step");
      } finally { await tidy37(); }
    });
    await check("8.37 controls: Esc and Delete in Scene work on a selected thing on the lot", async () => {
      try {
        const S = await sc37();
        S.scene.lot = {id: 7, name: "Lot 7", where: "front", turn: 0, things: true};
        S.room = {id: "stand-in", key: "room", rec: {place: {x: 0, y: 0, turn: 0}}, slot: undefined,
                  stage: {lot: {w: 20, d: 20, spot: [10, 7], level: 1, floors: [[1, 0]]}, things: [[4, "sofaclub", "sofa", "Sofa club", 1, 2, 0, 0]]}};
        S.lotSel = 4; q("#scTop [data-sc-tool=move]").click();
        await until(() => q("#scLotDrop"), "the thing on the lot selected");
        key("Escape", q("#scCv")); await sleep(100);
        ok(sceneOpen(), "Esc doesn't close Scene"); eq(S.lotSel, null, "it lets the thing go");
        S.lotSel = 4; q("#scTop [data-sc-tool=move]").click();
        key("Delete", q("#scCv"));
        await until(() => S.scene.lot?.gone?.includes(4), "Delete takes it off the lot");
        await said37(/Removed Sofa club from the lot\./);
        eq(S.done.length, 1, "as one step of Undo");
      } finally { await tidy37(); }
    });
    await check("8.37 controls: a locked piece in Scene says so when dragged, and Delete leaves it", async () => {
      try {
        const S = await sc37(), p = S.scene.items[0].place;
        S.scene.items[0].locked = true;
        drag37(200, 150, 230, 150);
        eq([p.x, p.y], [0, 0], "it doesn't move");
        await said37(/Locked: unlock it under In the scene to move it\./);
        key("Delete", q("#scCv")); await sleep(80);
        eq(S.scene.items.length, 1, "Delete leaves it");
        await said37(/Test chair is locked: unlock it under In the scene to remove it\./);
      } finally { await tidy37(); }
    });
    await check("8.37 controls: a Sim dragged off their seat in Scene stands up", async () => {
      try {
        const S = await sc37([sim("Arthur").guid]), r = S.scene.sims[0];
        r.seat = {item: 0, slot: 0}; r.stance = "sit";
        S.sel = ["s0", "i0"];
        drag37(200, 150, 230, 150);
        eq([r.seat, r.stance], [null, ""], "off the seat and no longer sitting");
        eq(S.done.length, 1, "one step of Undo");
      } finally { await tidy37(); }
    });
    // (a Sim with a stand-in skeleton of two bones, and three saved poses that fit it)
    const posed37 = n => ({q: [[0, 0, Math.sin(n / 10), Math.cos(n / 10)], [0, 0, 0, 1]], t: [[0, 0, 0], [0, 0, 0]]});
    const sim37 = async () => {
      const S = await sc37([sim("Arthur").guid]), a = S.actors[0];
      Object.assign(a, {err: "", busy: false, stage: a.stage || {stances: ["stand"]}, sk: {names: ["root", "spine"], at: {root: 0, spine: 1}, parent: [-1, 0], ...posed37(0)}});
      S.view = null; S.sel = ["s0"]; S.rtab = "pose";
      return [S, a];
    };
    await check("8.37 controls: arrowing down Scene's Saved poses list goes on to the next pose", async () => {
      const realFetch = window.fetch, poses = [1, 2, 3].map(n => ({id: "p" + n, name: "Pose " + n, bones: ["root", "spine"], pose: posed37(n)}));
      window.fetch = (u, ...x) => /\/api\/studio\/poses/.test(String(u)) ? Promise.resolve(new Response(JSON.stringify({poses}), {headers: {"Content-Type": "application/json"}})) : realFetch(u, ...x);
      try {
        const [, a] = await sim37();
        q("#scTop [data-sc-tool=move]").click();
        await until(() => q("#scPoseUse")?.options.length === 4, "the saved poses listed");
        const use = id => { const s = q("#scPoseUse"); s.value = id; s.dispatchEvent(new Event("change", {bubbles: true})); };
        use("p1");
        await until(() => JSON.stringify(a.sk.q) === JSON.stringify(posed37(1).q), "the first pose used");
        await until(() => q("#scPoseUse")?.value === "p1", "the list still showing the pose used, so the next arrow goes on from it");
        use("p2");
        await until(() => JSON.stringify(a.sk.q) === JSON.stringify(posed37(2).q), "the second pose used");
      } finally { window.fetch = realFetch; await tidy37(); }
    });
    await check("E8: the Do list has what the game has for them, puts them to it with what's there, and a moment held in its first frame is kept", async () => {
      const real = window.fetch, asked = [], json = o => Promise.resolve(new Response(JSON.stringify(o), {status: 200, headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o) => {
        const p = String(u?.url || u).replace(location.origin, "");
        if (p.startsWith("/api/studio/uses/")) return json({uses: [["u-paper", "Reading the newspaper", "sit"], ["u-easel", "Painting", "easel"]], does: [["u-paper", "Read the newspaper"], ["u-easel", "Paint at an easel"], ["u-piano", "Play the piano"]],
          plays: [["guitar", "play", "Play the guitar"]], adds: [["easel", "An easel", "easel"]]});
        if (p.includes("play=1") && /held\.json/.test(p)) { asked.push(p); return json({error: "not in this test"}); }
        return real(u, o);
      };
      try {
        await sc202(async (S, rec) => {
          const a = S.actors[0], it = S.items[0], X = StudioScene;
          a.stage = {object_poses: []}; a.sim = {...(a.sim || {guid: rec.guid}), age: "Elder"};
          eq(X.doList(0), [], "nothing until the tracker has said"); await until(() => X.doList(0).length, "the list");
          eq(X.doList(0), [["u|u-paper", "Read the newspaper", false], ["u|u-easel", "Paint at an easel", false], ["h|guitar|play", "Play the guitar", false]], "only what there's an animation for (no piano)");
          Object.assign(it, {use: "easel", slots: [[0, -0.6, 0, 0]]}); a.useProp = null;
          const n = S.scene.items.length, steps = S.done.length;
          await X.doThis(0, "u|u-easel").catch(() => 0);   // (drawing them again needs the game's files)
          eq([rec.stance, rec.seat && [rec.seat.item, rec.seat.slot], S.scene.items.length, S.done.length], ["u-easel", [0, 0], n, steps + 1], "at the easel that's there, in one step of Undo");
          eq(X.doList(0).map(x => x[2]), [false, true, false], "and marked");
          rec.seat = null; rec.stance = ""; rec.hold = "guitar|r|play";
          eq(X.doList(0).map(x => x[2]), [false, false, true], "what they hold is marked too");
          X.stopPlay(); S.playing = {who: [a], raf: 0, move: {key: "hold:guitar|play", i: 0, all: [0], ms: -3.2, at: new Map([[0, -3.2]])}};
          await X.kit.holdMove(); ok(asked.length === 1 && /[?&]tick=0\.0(&|$)/.test(asked[0]), "asked for its start: " + asked);
          rec.hold = "";
        });
      } finally { window.fetch = real; }
    });
    await check("1571, 1572: a hug with a photo Sim asks by age and sex, and a piece added for somebody goes where nobody is", async () => {
      const real = window.api, asked = [];
      await sc202(async (S, rec) => {
        const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer))), X = StudioScene, a = S.actors[0];
        const slab = (x, y, z, kind = {}) => ({mesh: {...kind, pos: b64(new Float32Array([-x, -y, 0, x, -y, 0, x, y, z, -x, y, z])), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3]))}});
        S.items.splice(0); S.scene.items.splice(0); a.sim = {...(a.sim || {}), guid: rec.guid, first: "Ann", age: "Adult", gender: "Female"};
        const one = {...rec, guid: "0123456789abcdef", name: "Photo", seat: null, place: {x: 1, y: 0, turn: 0}}, sofa = {rec: {place: {x: 0, y: 0, turn: 0}}, stage: {body: {parts: [slab(1.1, 0.5, 0.8)]}}, slots: [[0, 0, 0.5, 0]]};
        S.scene.sims.push(one); S.actors.push({...a, rec: one, sim: {guid: one.guid, first: "Photo", age: "Adult", gender: "Male"}});
        const put = () => { Object.assign(rec.place, {x: 0, y: 0, turn: 0}); Object.assign(sofa.rec.place, {x: 0, y: 0, turn: 0}); X.makeRoom(0, sofa, sofa.slots[0], 0.4); return sofa.rec.place; };
        const over = () => Math.abs(1 - sofa.rec.place.x) < 1.35 && Math.abs(sofa.rec.place.y) < 0.75;
        one.place.x = 3; put(); eq([sofa.rec.place.x, sofa.rec.place.y], [0, 0], "nobody near: it stays where they stand");
        one.place.x = 1; put(); ok(!over(), "clear of the one beside them: " + JSON.stringify(sofa.rec.place)); eq([rec.place.x, rec.place.y], [sofa.rec.place.x, sofa.rec.place.y], "and they went with it");
        const was = {...sofa.rec.place};
        // a wall on that side: another way
        const n = Math.hypot(was.x, was.y), wx = was.x / n * 0.7, wy = was.y / n * 0.7, len = 6, t = [-wy / 0.7 * len, wx / 0.7 * len], pos = new Float32Array([wx - t[0], wy - t[1], 0, wx + t[0], wy + t[1], 0, wx + t[0], wy + t[1], 3, wx - t[0], wy - t[1], 3]);
        const room = S.room; S.room = {id: "stand-in", key: "room", rec: {place: {x: 0, y: 0, turn: 0}}, slot: 2, stage: {body: {parts: [{mesh: {wall: true, pos: b64(pos), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3]))}}]}}}; S.view.places[2] = {x: 0, y: 0, turn: 0};
        put(); ok(!over() && sofa.rec.place.x * wx + sofa.rec.place.y * wy < 0.49, "not through the wall: " + JSON.stringify(sofa.rec.place));
        // (1642, 1643) nobody near, but a wall through the sofa: off it, on their side. In a small room, never out through its doorway
        const walls = (...segs) => ({mesh: {wall: true, pos: b64(new Float32Array(segs.flatMap(([a, b, c, d]) => [a, b, 0, c, d, 0, c, d, 3, a, b, 3]))), uv: b64(new Float32Array(8 * segs.length)), tri: b64(new Uint16Array(segs.flatMap((_, n) => [0, 1, 2, 0, 2, 3].map(v => v + 4 * n))))}});
        const roomOf = (...segs) => { S.room = {...S.room, stage: {body: {parts: [walls(...segs)]}}}; };
        one.place.x = 9; roomOf([0.8, -6, 0.8, 6]); put(); ok(sofa.rec.place.x + 1.1 < 0.8, "off the wall it was through: " + JSON.stringify(sofa.rec.place));
        roomOf([0.8, -6, 0.8, 6], [-0.8, -6, -0.8, 6]); $("#toast").replaceChildren(); put(); eq([sofa.rec.place.x, sofa.rec.place.y], [0, 0], "no room for it: left"); ok(/no clear place/.test($("#toast").textContent), $("#toast").textContent);
        one.place.x = 1; roomOf([-1.5, -1.2, 1.9, -1.2], [-1.5, -1.2, -1.5, 1.2], [1.9, -1.2, 1.9, 1.2], [-1.5, 1.2, -0.5, 1.2], [0.5, 1.2, 1.9, 1.2]);
        put(); ok(Math.abs(sofa.rec.place.y) < 1.2, "a small room with a doorway: it stays in the room: " + JSON.stringify(sofa.rec.place));
        // (1741) just inside a doorway: neither out through it nor left standing in it, but where there's nowhere else to go
        const doorAt = (x0, x1, y) => ({mesh: {pos: b64(new Float32Array([x0, y - 0.05, 0, x1, y - 0.05, 0, x1, y + 0.05, 2, x0, y + 0.05, 2])), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 3])), of: [5, 1]}});
        const doored = (...segs) => { S.room = {...S.room, stage: {body: {parts: [walls(...segs), doorAt(-0.5, 0.5, 0.6)]}, things: [[5, "doorvalue", "", "Door", 0, 0.5, 0, 0]]}}; };
        const bench = {...sofa, stage: {body: {parts: [slab(0.4, 0.9, 0.8)]}}}, setDown = () => { Object.assign(rec.place, {x: 0, y: 0, turn: 0}); Object.assign(bench.rec.place, {x: 0, y: 0, turn: 0}); X.makeRoom(0, bench, bench.slots[0], 0.4); return bench.rec.place.y; };
        const noLot = S.scene.lot; S.scene.lot = {id: 3}; one.place.x = 9; doored([-6, 0.6, -0.5, 0.6], [0.5, 0.6, 6, 0.6]); eq(X.doorways(S.room.stage).slice(0, 6).map(v => +v.toFixed(2)), [-0.5, 0.6, 0, 0.5, 0.6, 0], "the doorway, across its opening");
        const kept = setDown(); ok(kept + 0.9 <= 0.6, "clear of the doorway, on their own side: " + kept);
        doored([-6, 0.6, -0.5, 0.6], [0.5, 0.6, 6, 0.6], [-0.6, -0.5, 0.6, -0.5], [-0.6, -0.5, -0.6, 0.6], [0.6, -0.5, 0.6, 0.6]); ok(setDown() > 0.6, "no room on their side: through it, rather than nowhere: " + bench.rec.place.y); S.scene.lot = noLot;
        // (1691) Studio's own room, whose walls aren't marked as walls: a wall just in front, and they stay on their side of it
        one.place.x = 9; const plain = walls([-4, 0.6, 4, 0.6], [-4, -5, 4, -5], [-4, -5, -4, 0.6], [4, -5, 4, 0.6]); delete plain.mesh.wall; S.room = {...S.room, stage: {body: {parts: [plain]}}};
        const deep = {...sofa, stage: {body: {parts: [slab(0.8, 1.6, 0.8)]}}}; Object.assign(rec.place, {x: 0, y: 0, turn: 0}); Object.assign(deep.rec.place, {x: 0, y: 0, turn: 0}); X.makeRoom(0, deep, deep.slots[0], 0.4);
        ok(deep.rec.place.y + 1.6 < 0.6 && rec.place.y < 0.6, "out through the room's own wall: " + JSON.stringify(deep.rec.place));
        // (1692) a table: only where it's clear, or not at all
        const table = {key: "diningtable", rec: {place: {x: 0, y: 0, turn: 0}}, stage: sofa.stage}, fits = y => X.roomBy({x: 0, y: -2}, {x: 0, y, turn: 0}, [-1.1, -0.5, 1.1, 0.5], [0], table, null, true);
        eq([fits(-2), fits(0.3)], [[0, 0], null], "a table in the room, and one through its wall");
        // (1702) and off the lot's own things, but its dining chairs, which go under it
        const things = kind => { const m = walls([-1, -2, 1, -2]); delete m.mesh.wall; m.mesh.of = [8, 2]; S.scene.lot = {id: 3}; S.room = {...S.room, stage: {body: {parts: [m]}, things: [[8, "x", kind, "X", 0, -2, 0, 0]]}}; return fits(-2); };
        const lotWas = S.scene.lot; try { eq([things("sofa"), things("diningchair")], [null, [0, 0]], "a table through the lot's sofa, and over its chair"); } finally { S.scene.lot = lotWas; }
        S.room = null; S.scene.sims.push(...[...Array(16).keys()].map(n => [n % 4 - 1.5, (n >> 2) - 1.5]).map(([x, y], n) => ({...one, guid: "n" + n, place: {x, y, turn: 0}}))); $("#toast").replaceChildren();
        put(); ok(Math.hypot(sofa.rec.place.x, sofa.rec.place.y) >= 1 && /Ann.* moved \d\.\d m, to the nearest clear place/.test($("#toast").textContent), "moved a way off, and said so: " + $("#toast").textContent);
        S.scene.sims.splice(-16); $("#toast").replaceChildren();
        S.room = room; one.hidden = true; put(); eq([sofa.rec.place.x, sofa.rec.place.y], [0, 0], "somebody hidden isn't in the way"); one.hidden = false;
        // (1584) a chair of the lot's own on a raised floor: they sit at its height, and dragged off it they're back on the scene's floor
        const its = S.items, up = {rec: {model: "lot_3_790_p638", place: {x: 2, y: 0, turn: 0}}, stage: sofa.stage, slots: [[0, 0, 0.638, 0]]}; S.items = [up]; rec.seat = {item: 0, slot: 0}; delete rec.place.z;
        try {
          X.seatPlace(0); eq(rec.place.z, undefined, "drawn again: as it was left"); X.seatPlace(0, true); eq([rec.place.x, rec.place.z], [2, 0.638], "sat down on it: at its height");
          up.rec.place.z = 0.1; X.seatPlace(0, true); eq(rec.place.z, 0.738, "the piece raised as well"); X.unseat(0, true); eq([rec.seat, rec.place.z], [null, 0.1], "dragged off it");
          rec.seat = {item: 0, slot: 0}; up.rec.model = ""; delete up.rec.place.z; X.seatPlace(0, true); eq(rec.place.z, undefined, "a chair on the floor: on the floor");
          const lot = S.scene.lot, room2 = S.room; S.items = []; Object.assign(rec.place, {x: 0, y: 0});
          S.scene.lot = {id: 3, turn: 0, gone: []}; S.room = {slot: 2, stage: {things: [[7, "tabledining", "diningtable", "Table", 0, -1, 0.02, 0]]}};
          try { const near = [X.tableNear(S.actors[0])]; S.scene.lot.gone = [7]; near.push(X.tableNear(S.actors[0])); eq(near, [true, false], "the lot's own table counts as one, unless it's been taken away"); } finally { S.scene.lot = lot; S.room = room2; }
        } finally { S.items = its; rec.seat = null; delete rec.place.z; }
        // (1583) the piece they get up from is still there: the new one goes beside it, not through it
        const items = S.items, bed = {rec: {place: {x: 0, y: 0, turn: 0}}, stage: sofa.stage, slots: sofa.slots}; one.place.x = 9; S.items = [bed]; rec.seat = {item: 0, slot: 0};
        const thing = (z0, z1) => ({key: "thing", rec: {place: {x: 0, y: 0, turn: 0}}, slots: [], stage: {body: {parts: [{mesh: {pos: b64(new Float32Array([-1, -1, z0, 1, -1, z0, 1, 1, z1, -1, 1, z1]))}}]}}});
        try {
          put(); ok(Math.abs(sofa.rec.place.x) >= 2.2 || Math.abs(sofa.rec.place.y) >= 1, "clear of the piece they left: " + JSON.stringify(sofa.rec.place));
          // (1653) a rug is stood on and a lamp hangs over it; a low table is in the way
          rec.seat = null; for (const [z0, z1, stays] of [[0, 0.02, true], [2, 2.6, true], [0, 0.4, false]]) { S.items = [thing(z0, z1)]; put(); eq(sofa.rec.place.x === 0 && sofa.rec.place.y === 0, stays, `a thing from ${z0} to ${z1} m`); }
          const tub = {...thing(0, 0.1), stage: {...thing(0, 0.1).stage, holes: [[0, 0, 0, 0, -1, -1, 1, 1]]}}; S.items = [tub]; put(); ok(Math.hypot(sofa.rec.place.x, sofa.rec.place.y) > 1, "a sunken tub, however low its rim: " + JSON.stringify(sofa.rec.place));
          // (the lot's own: its opening, where the lot and the tub are turned)
          const had = S.room, at = S.view.places[2]; S.items = []; S.view.places[2] = {x: 1, y: 0, turn: Math.PI / 2};
          try {
            const own = (z, ...h) => { S.room = {...had, slot: 2, stage: {body: {parts: []}, holes: [[0, 1, z, ...h]]}}; put(); return Math.hypot(sofa.rec.place.x, sofa.rec.place.y); };   // (its middle where they stand)
            ok(own(0, 0, -1, -1, 1, 1) > 1, "not over a lot's own sunken tub: " + JSON.stringify(sofa.rec.place)); eq(own(3, 0, -1, -1, 1, 1), 0, "one a storey up isn't in the way");
            eq([own(0, 0, 2, -1, 3, 1), own(0, Math.PI, 2, -1, 3, 1), own(0, 0, -1, 0.3, 1, 2) > 0, own(0, 0, 0.8, -1, 3, 1)], [0, 0, true, 0], "only where it is");
          } finally { S.room = had; S.view.places[2] = at; }
        } finally { S.items = items; rec.seat = null; one.place.x = 1; }
        window.api = async (p, b) => { if (/pair\.json/.test(p)) { asked.push(p); return {error: "not in this test"}; } return real(p, b); };
        for (const x of S.actors) Object.assign(x, {err: "", busy: false, stage: {pairs: [["hug", "Hug", 0.5, "ab"]]}});
        try { S.sel = ["s0", "s1"]; Object.assign(rec.place, {x: 0, y: 0, turn: 0}); await X.playPair("hug"); } finally { window.api = real; }
        eq(asked, ["/api/studio/pair.json?pair=hug&aa=3&sa=f&ab=3&sb=m"], "what's asked for a photo Sim");
        // (1579) stood up for a hug where somebody else is standing: the two go where nobody is
        const pairAt = () => X.roomBy(rec.place, rec.place, [-0.35, -0.3, 0.35, 0.9], [0, 1]);
        eq(pairAt(), [0, 0], "nobody else: they stay");
        S.scene.sims.push({...one, guid: "z", place: {x: 0, y: 0.5, turn: 0}}); const by = pairAt();
        ok(by && Math.hypot(by[0], by[1]) >= 0.4, "past the one standing there: " + by); S.scene.sims.pop();
        S.scene.sims.pop(); S.actors.pop(); S.sel = []; S.err = "";
      });
    });
    await check("2398: asleep in bed, their feet rest on it, not inside it, and nothing above the legs moves", async () => {
      await sc202(async (S, rec) => {
        const X = StudioScene, M = S3, b64 = v => btoa(String.fromCharCode(...new Uint8Array(v.buffer)));
        const bones = [["pelvis", -1, [0, 0, 0]], ...[-1, 1].flatMap((d, k) => ["thigh", "calf", "foot"].map((n, j) => ["lr"[k] + "_" + n, j ? 3 * k + j : 0, [[0.08 * d, 0, -0.05], [0, 0.45, 0], [0, 0.43, 0]][j]])), ["head", 0, [0, 0, 0.6]]];
        const base = M.skeleton(bones.map(([n, p, t], i) => [n, p, i, ...(/thigh/.test(n) ? [-Math.SQRT1_2, 0, 0, Math.SQRT1_2] : [0, 0, 0, 1]), ...t]));   // (a leg's bones point along it, as the game's do)
        // two feet of one point each, at the ankle, well inside the mattress or over it as the Sim's hips are put lower or higher
        const feet = ["l_foot", "r_foot"].map(n => base.at[n]), joints = new Float32Array(7 * (Math.max(...feet) + 1));
        for (let j = 0; j < joints.length; j += 7) joints[j + 3] = 1;
        const mesh = {pos: b64(new Float32Array([0, 0, 0, 0, 0, 0])), rig: {idx: b64(new Uint8Array([feet[0], 0, 0, 0, feet[1], 0, 0, 0])), w: b64(new Float32Array([1, 0, 0, 0, 1, 0, 0, 0])), joints: b64(joints)}};
        const stage = {body: {parts: [{mesh}]}, object_poses: [["o-sleepback", "Asleep on their back", "bed"]]}, z = (sk, n) => M.world(sk)[sk.at[n]].t[2];
        const at = up => { const sk = M.copySk(base); sk.t[0] = [0, 0, up - z(sk, "l_foot")]; return sk; };
        const was = at(0.6), sk = X.feetUp(at(0.6), stage);
        for (const n of ["l_foot", "r_foot"]) ok(Math.abs(z(sk, n) - 0.698) < 0.002, n + " on the bed, pressed in a little: " + z(sk, n));
        for (const n of ["pelvis", "head"]) ok(M.len(M.sub(M.world(sk)[sk.at[n]].t, M.world(was)[was.at[n]].t)) < 1e-6, n + " where it was");
        eq(X.feetUp(at(0.75), stage).q, base.q, "feet already over the bed are left alone");
        // and the pose they start in: only asleep, and only where their age has it
        const rows = s => s.names.map((n, i) => [n, s.parent[i], s.num[i], ...s.q[i], ...s.t[i]]), starts = (stance, st) => { const x = {rec: {stance}}; X.startIn(x, st, rows(at(0.6))); return +z(x.start0, "l_foot").toFixed(2); };
        eq([starts("o-sleepback", stage), starts("u-sleepside", stage), starts("o-relax", stage), starts("o-sleepback", {...stage, object_poses: []})].map(h => h > 0.69), [true, true, false, false], "raised only asleep");
      });
    });
    await check("2397: two who cuddle in bed or on a sofa are each on their own side of it after Stop, never in one spot", async () => {
      await sc202(async (S, rec) => {
        const X = StudioScene, real = window.api, room = S.room, items = S.items; S.room = null;
        const one = {...rec, guid: "b", place: {x: 3, y: 0, turn: 0}}, a = S.actors[0], b = {...a, rec: one, slot: undefined, sk: S3.copySk(a.sk)};
        S.scene.sims.push(one); S.actors.push(b);
        // a clip of one still frame: the hips a little to one side of the spot between them
        const b64 = v => btoa(String.fromCharCode(...new Uint8Array(new Float32Array(v).buffer))), hips = a.sk.num[a.sk.at.pelvis];
        const clip = y => ({fps: 30, frames: 2, bones: [hips], data: b64([0, 0, 0, 1, 0, y, 0.7, 0, 0, 0, 1, 0, y, 0.7])}), bed = {...items[0], use: "bed", slots: [[0.17, 0.4, 0, Math.PI / 2], [0.83, 0.4, 0, Math.PI / 2]]};
        const at = () => [rec, one].map(r => [+r.place.x.toFixed(2), +r.place.y.toFixed(2)]), apart = () => Math.hypot(rec.place.x - one.place.x, rec.place.y - one.place.y);
        for (const x of S.actors) Object.assign(x, {err: "", busy: false, stage: {pairs: [["bedspoon", "Cuddle asleep in bed", "bed", "ab"]], object_poses: [["o-sleepback", "Asleep on their back", "bed"], ["u-sleepside", "Asleep on their side", "bed"]]}});
        window.api = async (p, o) => (/pair\.json/.test(p) ? {a: clip(-0.25), b: clip(0.2)} : real(p, o));
        const busyWas = S.actors.map(x => x.busy);
        try {
          Object.assign(bed.rec.place, {x: 0, y: 0, turn: 0}); S.items = [bed]; S.sel = ["s0", "s1"];
          // (nothing is fetched here: they keep the drawing they have)
          for (const x of S.actors) x.busy = true;
          const n = S.done.length; await X.playPair("bedspoon");
          ok(S.playing, "it plays: " + S.err); eq(at(), [[0.5, 0.4], [0.5, 0.4]], "from the spot between them while it plays");
          X.stopPlay(); eq(at(), [[0.83, 0.4], [0.17, 0.4]], "after Stop, each on the side the clip has them");
          eq([rec.stance, one.stance, S.done.length - n], ["u-sleepside", "u-sleepside", 1], "asleep on their sides, in one step of Undo");
          await X.playPair("bedspoon"); X.stopPlay(); eq(S.done.length - n, 1, "played again: no step of Undo of its own"); ok(apart() > 0.6, "and still apart");
          // somebody already asleep on one side: only one of the two fits, and the other stands beside the bed
          rec.seat = one.seat = null; S.scene.sims.push({...one, guid: "c", seat: {item: 0, slot: 0}, stance: "o-sleepback", place: {x: 0.17, y: 0.4, turn: 0}}); S.actors.push({...b, rec: S.scene.sims[2]});
          await X.playPair("bedspoon"); X.stopPlay(); S.scene.sims.pop(); S.actors.pop();
          eq([rec.seat, one.seat], [{item: 0, slot: 1}, null], "one has the free side"); ok(one.place.x < 0 || one.place.x > 1, "the other is beside the bed: " + JSON.stringify(one.place));
          // Stand up: out on their own side, not a step into its middle
          for (const [sl, x] of [[0, -0.43], [1, 1.43]]) { rec.seat = {item: 0, slot: sl}; X.seatPlace(0, true); X.offSeat(0); eq([+rec.place.x.toFixed(2), rec.seat], [x, null], "up from side " + sl); }
        } finally { window.api = real; S.actors.forEach((x, k) => { x.busy = busyWas[k]; }); S.items = items; S.scene.sims.length = 1; S.actors.length = 1; S.sel = []; S.err = ""; S.room = room; rec.seat = null; }
      });
    });
    await check("1573, 1574: a piece in front of who's put to it turns the view; the menu key opens the right-click menu for what's selected", async () => {
      await sc202(async (S, rec) => {
        const X = StudioScene, b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer))), it = S.items[0], room = S.room; S.room = null;
        it.stage = {body: {parts: [{mesh: {pos: b64(new Float32Array([-0.5, 0, 0, 0.5, 0, 0, 0.5, 0, 2, -0.5, 0, 2])), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3]))}}]}};
        const cam = S.scene.camera, look = y => { Object.assign(it.rec.place, {x: 0, y, turn: 0}); Object.assign(cam, {yaw: 0, pitch: 0, pan: [0, 0]}); X.showDoing(0); return Math.abs(cam.yaw); };
        const both = [look(0.6), look(-0.6)].sort((a, b) => a - b);   // (one side is between them and the camera, the other behind them)
        ok(both[0] === 0 && both[1] > 0.4, "turned only where it's in the way: " + both);
        S.sel = ["i0"]; q("#scCv").focus(); key("ContextMenu", q("#scCv"));
        ok(!q("#scCtx").hidden && q("#scCtx [data-sc-edit=dup]"), "the menu key: the selected piece's menu");
        const rows = [...q("#scCtx").querySelectorAll("button:not([disabled])")]; eq(document.activeElement, rows[0], "on its first row");
        key("ArrowDown", rows[0]); eq(document.activeElement, rows[1], "down a row"); key("ArrowUp", rows[1]); key("ArrowUp", rows[0]); eq(document.activeElement, rows.at(-1), "and round to the last");
        key("Escape", rows.at(-1)); eq([q("#scCtx").hidden, document.activeElement], [true, q("#scCv")], "Esc closes it, back at the picture");
        S.playing = {who: [], raf: 0}; key("F10", q("#scCv"), {shiftKey: true}); ok(q("#scCtx").hidden && /Stop what's playing first/.test(q("#toast").textContent), "said while something plays"); S.playing = null;
        S.room = room; S.sel = [];
      });
    });
    await check("1115: a Sim's frame leaves out the game's own aids; Front and Fit turn away from what's in the way", async () => {
      await sc202(async (S, rec, at) => {
        const bone = (n, p, x, z) => [n, p, p + 1, 0, 0, 0, 1, x, 0, z], base = [bone("root_trans", -1, 0, 0), bone("pelvis", 0, 0, 0.95), bone("spine2", 1, 0, 0.3), bone("l_hand", 1, -0.3, 0), bone("r_hand", 1, 0.3, 0), bone("head", 1, 0, 0.7)];
        const wide = () => { S.sel = []; const c = at([0, 0, 0.9], 0); drag37(c.x, c.y, c.x, c.y); return parseFloat(q("#scSelMarks i").style.width); };
        S.actors[0].sk = S3.skeleton(base); const plain = wide();
        S.actors[0].sk = S3.skeleton([...base, bone("l_hand_ikctr", 1, -1.4, 0.5), bone("r_hand_ikpole", 1, 1.4, 0.5)]);
        eq([plain > 0, wide()], [true, plain], "the frame's no wider for them");
        const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
        const wall = (x, y, z0 = 0) => ({wall: true, pos: b64(new Float32Array([-x, y, z0, x, y, z0, x, y, 3, -x, y, 3])), uv: b64(new Float32Array(8)), tri: b64(new Uint16Array([0, 1, 2, 0, 2, 3]))});
        const lot = {id: 7, name: "Lot 7", where: "front", turn: 0, things: true}, view = async (what, ...walls) => {
          S.scene.lot = {...lot, ...(cutTo ? {walls: cutTo} : {})}; S.scene.camera.yaw = 0; S.scene.camera.pitch = 0;
          S.room = {id: "stand-in", key: "room", rec: {place: {x: 0, y: 0, turn: 0}}, slot: 2, stage: {body: {parts: walls.filter(m => m !== "things").map(mesh => ({mesh}))}, things: walls.includes("things") ? [[12, "figtree", "plant", "Fig tree", 0, 1, 0, 0]] : undefined, lot: {w: 20, d: 20, spot: [10, 7], level: 1, floors: [[1, 0]]}}};
          S.view.places[2] = {x: 0, y: 0, turn: 0};
          q("#scViewMenu").click(); (await until(() => q(`[data-sc-view="${what}"]`), what)).click(); await sleep(60);
          return Math.round(S.scene.camera.yaw * 180 / Math.PI);
        };
        let cutTo = "";
        S.actors[0].stage = {body: {parts: []}};   // (Fit goes by who's drawn)
        const said = () => qa("#toast .toast").filter(t => /in the way/.test(t.textContent));
        eq([await view("front"), said().length], [0, 0], "nothing in the way: from the front");
        eq([await view("front", wall(0.6, 1.5)), said().length], [30, 0], "a pillar in the way: round it");
        eq([await view("fit", wall(4, 1.2)), said().length], [90, 0], "Fit goes further round, past a wall");
        eq([await view("front", wall(6, 1)), said().length], [0, 1], "a wall no turn of Front gets past: said");
        const words = () => said()[0]?.firstChild.textContent, name = S.scene.sims[0].name;
        eq(words(), `A wall is in the way of ${name}.`, "(1278) what by, and who");
        said()[0].querySelector(".toast-act").click(); await until(() => S.scene.lot?.walls === "cut", "Cut the walls away");
        eq(said().length, 0, "and that's gone");
        // (1147) Side does the same, or shows their other side
        eq([await view("side"), said().length], [-90, 0], "nothing in the way: from the side");
        const beside = (x, w) => { const m = wall(w, 0), p = new Float32Array([x, -w, 0, x, w, 0, x, w, 3, x, -w, 3]); return {...m, pos: b64(p)}; };
        eq([await view("side", beside(-1, 6)), said().length], [90, 0], "a wall beside them: from their other side");
        // (1141) walls cut away go only where they're nearer the camera than the middle of the picture: one just in front of someone still hides them
        const round = r => Array.from({length: 24}, (_, i) => { const a = i * Math.PI / 12, b = a + Math.PI / 12, m = wall(1, 0), at = t => [r * Math.sin(t), r * Math.cos(t)]; return {...m, pos: b64(new Float32Array([...at(a), 0, ...at(b), 0, ...at(b), 3, ...at(a), 3]))}; });
        S.items[0].rec.hidden = true;   // (just the Sim for Fit)
        // (1234) hips behind a rail: Fit stays in front of them rather than showing their backs
        const low = (x, y, z) => { const m = wall(x, y); return {...m, wall: undefined, pos: b64(new Float32Array([-x, y, 0, x, y, 0, x, y, z, -x, y, z]))}; };
        eq([await view("fit", low(3, 0.5, 1.05)), said().length], [0, 0], "a rail in front of their hips");
        // (1278) a thing on the lot by its name, and where a turn shows everyone, that's offered: Front stays while the one chosen is clear (1209)
        const thing = {...low(0.4, 1, 3), of: [12, 2]}, was = [...S.actors];
        eq([await view("front", {...low(6, 1, 3), of: [12, 2]}, "things"), words()], [0, `“Fig tree” is in the way of ${name}: move the scene, or turn the picture.`], "by its name");
        S.actors.push({...S.actors[0], rec: {...S.actors[0].rec, name: "Buck", place: {x: 1.2, y: 0, turn: 0}}, slot: 3}); S.view.places[3] = {x: 1.2, y: 0, turn: 0};
        const post = {...thing, pos: b64(new Float32Array([0.5, 1, 0, 1.2, 1, 0, 1.2, 1, 3, 0.5, 1, 3]))};
        eq([await view("front", post, "things"), words()], [0, "“Fig tree” is in the way of Buck."], "the one beside them");
        const t0 = performance.now(); said()[0].querySelector(".toast-act").click();
        eq([said().length, S.scene.camera.yaw !== 0, performance.now() - t0 < 200], [0, true, true], "Turn to see everyone");
        // one Sim behind another
        S.view.places[3] = {x: 0, y: -1.5, turn: 0}; S.actors[1].rec.place = {x: 0, y: -1.5, turn: 0};
        eq([await view("front"), words()], [0, `${name} is in the way of Buck: turn the picture.`], "behind another Sim");
        S.actors.length = was.length;
        cutTo = "cut"; eq([await view("front", wall(6, 1)), said().length], [0, 0], "a wall nearer the camera is cut away");
        await view("fit", ...round(0.28)); eq(said().length, 1, "walls close round them aren't: said");
        said()[0].querySelector(".toast-act").click(); await until(() => S.scene.lot?.walls === "down", "Take the walls down");
        eq(said().length, 0, "and that's gone");
      });
    });
    await check("1112: a scene saved by 8.77 has the things taken off its lot put at the height they stand at", async () => {
      const real = window.api, asked = [], S = StudioScene.state, piece = (n, z) => ({key: "chair", label: "Test chair", place: {x: 0, y: 0, turn: 0}, model: `lot_7_${n}_${z}`});
      window.api = (p, b) => {
        if (p.startsWith("/api/studio/lot.json")) return Promise.resolve({body: {parts: []}, room: true, noshadow: true, noframe: true, label: "Lot", slots: [], use: "", lot: {w: 30, d: 30, spot: [20, 15], level: 2, floors: [[1, 0], [2, 3]], off: {4: 0, 5: 0.02, 6: -0.5}}});
        if (p.startsWith("/api/studio/lotthing.json")) { asked.push(p.replace(/.*&n=(\d+)&dz=([-.\d]+).*/, "$1 $2")); return Promise.resolve({body: {parts: []}, slots: [], use: ""}); }
        return real(p, b);
      };
      try {
        await Studio.scene({}); await until(() => sceneOpen() && S.scene, "Scene");
        const doc = StudioScene.kit.sceneDoc();
        await StudioScene.kit.openDoc({...doc, lot: {id: 7, name: "Lot 7", where: "inside", turn: 0, things: true, level: 2, gone: [4, 5, 6]}, items: [piece(4, "p1609"), piece(5, "p20"), piece(6, "p1109")]});
        await until(() => asked.length >= 3, "the pieces asked for");
        eq([asked.sort(), S.scene.items.map(i => i.model)], [["4 0", "5 0.02", "6 -0.5"], ["lot_7_4_p0", "lot_7_5_p20", "lot_7_6_m500"]], "each at its own height, the right one left alone");
      } finally { window.api = real; await tidy37(); }
    });
    await check("8.37 controls: moving Scene's timeline says when a changed pose wasn't kept, with Go back", async () => {
      try {
        const [S, a] = await sim37(), r = S.scene.sims[0];
        r.keys = [{at: 0, ...posed37(0), place: {x: 0, y: 0, turn: 0}}, {at: 2, ...posed37(5), place: {x: 1, y: 0, turn: 0}}];
        S.anim = true; S.time = 0; q("#scTop [data-sc-tool=move]").click();
        await until(() => q("#scTimeAt"), "the timeline");
        const to = v => { const t = q("#scTimeAt"); t.value = String(v); t.dispatchEvent(new Event("input", {bubbles: true})); };
        to(0); await sleep(50);
        ok(!/wasn't kept/.test(q("#toast")?.textContent || ""), "nothing said when nothing changed");
        a.sk.q[1] = [0, 0.5, 0, Math.sqrt(0.75)]; r.place.x = 0.3;   // (posed and moved by hand)
        to(1);
        await said37(/The change at 0\.0 s wasn't kept: use Pose here to keep a pose\./);
        ok(Math.abs(r.place.x - 0.5) < 1e-6, "the timeline's in-between place shown");
        qa("#toast .toast-act").find(b => b.textContent === "Go back").click();
        eq([S.time, r.place.x, a.sk.q[1]], [0, 0.3, [0, 0.5, 0, Math.sqrt(0.75)]], "Go back brings the change back");
      } finally { await tidy37(); }
    });
    await check("8.37 controls: Ctrl+Z works straight after drawing on the Lot maker's plan", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: false});
      q('#studioLots [data-lm-start="empty"]').click();
      await until(() => q("#lmPlan") && StudioLots.state.pt, "the plan");
      q('#studioLots [data-lm-size="30x30"]').click();
      const L = StudioLots.state, cv = q("#lmPlan"), r = cv.getBoundingClientRect();
      const at = (x, y) => ({bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * L.pt, clientY: r.top + (y + 1) * L.pt});
      document.activeElement?.blur();
      cv.dispatchEvent(new PointerEvent("pointerdown", at(12.5, 12.5))); cv.dispatchEvent(new PointerEvent("pointermove", at(15.5, 14.5))); cv.dispatchEvent(new PointerEvent("pointerup", at(15.5, 14.5)));
      ok(L.segs.size > 0, "a room is drawn");
      eq(document.activeElement && document.activeElement.id, "lmPlan", "the plan has the keyboard after a click on it");
      key("z", document.activeElement, {ctrlKey: true});
      eq(StudioLots.state.segs.size, 0, "Ctrl+Z takes the room away");
      key("y", document.activeElement, {ctrlKey: true});
      ok(StudioLots.state.segs.size > 0, "and Ctrl+Y puts it back");
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× closes the Lot maker");
    });
    // (8.37 controls) the Lot maker on an empty 30 by 30 home lot, with the plan's pointer and key helpers
    const lmReply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
    async function lmOpen(start = "empty") {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: false});
      q(`#studioLots [data-lm-start="${start}"]`).click();
      if (start === "empty") {
        await until(() => q("#lmPlan") && StudioLots.state.pt, "the plan");
        q('#studioLots [data-lm-size="30x30"]').click();
      }
      const L = StudioLots.state, cv = () => q("#lmPlan");
      const at = (x, y, more = {}) => { const r = cv().getBoundingClientRect(); return {bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * L.pt, clientY: r.top + (y + 1) * L.pt, ...more}; };
      const drag = (a, b) => { cv().dispatchEvent(new PointerEvent("pointerdown", at(...a))); cv().dispatchEvent(new PointerEvent("pointermove", at(...b))); cv().dispatchEvent(new PointerEvent("pointerup", at(...b))); };
      const click = (x, y) => cv().dispatchEvent(new PointerEvent("pointerdown", at(x, y)));
      const tool = k => q(`#studioLots [data-lm-tool="${k}"]`).click();
      const pick = k => { const s = q("#lmThing"); s.value = k; s.dispatchEvent(new Event("change", {bubbles: true})); };
      const note = () => q("#lmPlanNote").textContent;
      return {L, cv, at, drag, click, tool, pick, note};
    }
    async function lmClose() { q("#lmClose").click(); await until(() => !q("#studioLots"), "× closes the Lot maker"); }
    const LM_OFFER = {tested: false, things: [{key: "Base/00000001/30", kind: "window", name: "Window double hung"}, {key: "Base/00000001/40", kind: "thing", name: "Fridge cheap"},
                                              {key: "Base/00000001/50", kind: "thing", name: "Sofa value", parts: [[0, 0], [1, 0], [2, 0]], dir: 2}]};
    async function lmWith(routes, fn) {   // (the tracker's answers for some addresses, the rest as they are)
      const realFetch = window.fetch;
      window.fetch = (u, o, ...a) => { const r = Object.keys(routes).find(k => String(u).startsWith(k)); return r ? Promise.resolve(routes[r](o && o.body ? JSON.parse(o.body) : null)).then(lmReply) : realFetch(u, o, ...a); };
      try { await fn(); } finally { window.fetch = realFetch; }
    }
    await check("8.37 controls: a floor dragged partly off the clear part keeps the tiles laid", async () => {
      const {L, drag, tool, note} = await lmOpen();
      tool("floor"); L.ground = new Set();
      drag([0.5, 13.5], [4.5, 13.5]);
      eq([...L.tiles.keys()].sort(), ["2,13", "3,13", "4,13"], "the tiles on the clear part are laid");
      ok(/the rest was left/.test(note()), "and the note says the rest was left: " + note());
      await lmClose();
    });
    await check("8.37 controls: Ctrl+Z works after a click on empty space in the Lot maker", async () => {
      const {L, drag} = await lmOpen();
      drag([12.5, 12.5], [15.5, 14.5]);
      document.activeElement?.blur();
      ok(document.activeElement === document.body, "the keyboard is nowhere");
      key("z", document.body, {ctrlKey: true});
      eq(L.segs.size, 0, "Ctrl+Z takes the room away");
      await lmClose();
    });
    await check("8.37 controls: Ctrl+Z works straight after choosing from a list in the Lot maker", async () => {
      const {L, drag} = await lmOpen();
      drag([12.5, 12.5], [15.5, 14.5]);
      const s = q("#lmWall"); s.focus(); s.dispatchEvent(new Event("change", {bubbles: true}));
      key("z", s, {ctrlKey: true});
      eq(L.segs.size, 0, "Ctrl+Z on the Walls list takes the room away");
      key("y", q("#lmWall"), {ctrlKey: true});
      ok(L.segs.size > 0, "and Ctrl+Y puts it back");
      const nm = q("#lmName"); nm.focus(); key("z", nm, {ctrlKey: true});
      ok(L.segs.size > 0, "in the name box, Ctrl+Z is the box's own");
      await lmClose();
    });
    await check("8.37 controls: an Undo is kept, so the lot opens again without the undone room", async () => {
      const kept = [];
      await lmWith({"/api/studio/lots/keep": b => { kept.push(b); return {id: "eeeeeeeeeeeeeeee", saved: 1}; }}, async () => {
        const {drag} = await lmOpen();
        drag([12.5, 12.5], [15.5, 14.5]); drag([18.5, 12.5], [20.5, 14.5]);
        await StudioLots.keep();
        const n = kept.length, walls = kept[n - 1].lot.plan.walls.length;
        q("#lmUndoStep").click();
        await lmClose();
        await until(() => kept.length > n, "the undo kept as the Lot maker closes");
        ok(kept[kept.length - 1].lot.plan.walls.length < walls, "kept without the second room");
      });
    });
    await check("8.37 controls: Clear on a kept lot is kept, so Carry on doesn't bring the walls back", async () => {
      const kept = [];
      await lmWith({"/api/studio/lots/keep": b => { kept.push(b); return {id: "eeeeeeeeeeeeeeee", saved: 1}; }}, async () => {
        const {L, drag} = await lmOpen();
        drag([12.5, 12.5], [15.5, 14.5]);
        await StudioLots.keep();
        eq(L.planId, "eeeeeeeeeeeeeeee", "kept once");
        const n = kept.length;
        q("#lmClear").click();
        await lmClose();
        await until(() => kept.length > n, "the cleared lot kept as the Lot maker closes");
        eq([kept[kept.length - 1].id, kept[kept.length - 1].lot.plan.walls, kept[kept.length - 1].lot.plan.floors], ["eeeeeeeeeeeeeeee", [], []], "kept empty, as the same lot");
      });
    });
    await check("8.37 controls: Turn it asks before losing changes made since Build it", async () => {
      const tiles = [], asked = [], built = [], realAsk = window.ask;
      for (let x = 12; x < 18; x++) for (let y = 13; y < 17; y++) tiles.push([x, y]);
      const area = {credit: "Map data © OpenStreetMap contributors, ODbL", centre: [52.2, 0.13], left_out: 0,
                    buildings: [{id: "way/1", name: "Rose Cottage", kind: "house", levels: 1, height: null, roof: "", outline: [[-3, -2], [3, -2], [3, 2], [-3, 2]], holes: [], across: [6, 4]}]};
      window.ask = async o => { asked.push(askText(o)); return false; };
      try {
        await lmWith({"/api/studio/lots/area": () => area, "/api/studio/lots/keep": () => ({id: "ffffffffffffffff", saved: 1}),
                      "/api/studio/lots/building": b => { built.push(b); return {template: [30, 30], at: [12, 13], tiles, storeys: 1, roof: "", roofs: [], across: [6, 4], lined_up: 0, turn: b.turn ?? 0, match: 0.9, levels: 1}; }}, async () => {
          const {L, drag, tool} = await lmOpen("building");
          await until(() => q("#lmBldPlace"), "Find the building");
          const place = q("#lmBldPlace"); place.value = "52.2, 0.13"; place.dispatchEvent(new Event("input", {bubbles: true}));
          q("#lmBldFind").click();
          await until(() => q("#lmBldBuild") && !q("#lmBldBuild").disabled, "the building found");
          q("#lmBldBuild").click();
          await until(() => L.w === 30 && StudioLots.building.made && !StudioLots.building.busy && L.pt, "built");
          q("#lmBldTurn").click();
          await until(() => built.length === 2 && !StudioLots.building.busy, "with nothing changed, Turn it turns it straight away");
          eq(asked.length, 0, "nothing asked");
          tool("room"); drag([20.5, 12.5], [22.5, 14.5]);
          const n = L.up[0].segs.size;
          q("#lmBldTurn").click();
          await until(() => asked.length, "asked first");
          ok(asked.length === 1 && /Turning it builds it again/.test(asked[0]), "asked first: " + asked.join(" | "));
          await sleep(60);
          eq([built.length, L.up[0].segs.size], [2, n], "No keeps the room drawn since");
          window.ask = realAsk;
          await lmClose();
          await StudioLots.keep();
        });
      } finally { window.ask = realAsk; StudioLots.building.place = ""; }
    });
    await check("8.37 controls: a sofa can't overlap a thing, stick out of the clear part or go across a wall", async () => {
      await lmWith({"/api/studio/lots/things.json": () => LM_OFFER}, async () => {
        const {L, drag, click, tool, pick, note} = await lmOpen();
        tool("things"); await until(() => q("#lmThing"), "the things list");
        pick("Base/00000001/40"); click(13.5, 12.5);
        eq(L.things.length, 1, "a fridge on 13, 12");
        pick("Base/00000001/50"); L.thingDir = 2;
        click(13.5, 13.5);   // (its seats on 13, 13 to 13, 11: one under the fridge)
        ok(/already/.test(note()) && L.things.length === 1, "a seat over the fridge is refused: " + note());
        click(20.5, 3.5);    // (its seats would reach 20, 1, off the clear part)
        ok(/doesn't fit/.test(note()) && L.things.length === 1, "a seat off the clear part is refused: " + note());
        tool("wall"); drag([20, 13], [21, 13]);
        ok(L.segs.has("20,13,h"), "a wall between 20, 12 and 20, 13");
        tool("things"); await until(() => q("#lmThing"), "the things list again");
        L.thingDir = 2; click(20.5, 13.5);
        ok(/across a wall/.test(note()) && L.things.length === 1, "a sofa across the wall is refused: " + note());
        click(22.5, 13.5);
        eq(L.things.length, 2, "and one clear of it goes down");
      });
      await lmClose();
    });
    await check("8.44: stairs go on the ground floor, up to a floor upstairs, and open the floor over them", async () => {
      const line = [[0, 0, 0], [-1, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0], [1, 0, 1], [2, 0, 1], [3, 0, 1], [4, 0, 1]];
      const offer = {tested: true, things: [{key: "Base/00000011/210", kind: "stairs", name: "Straight stairs, quaint", parts: line.map(p => p.slice(0, 2)), storeys: line.map(p => p[2]), dir: 4},
                                            {key: "Base/00000001/40", kind: "thing", name: "Fridge cheap"}, {key: "Base/00000001/20", kind: "door", name: "Door value"}]};
      await lmWith({"/api/studio/lots/things.json": () => offer}, async () => {
        const {L, drag, click, tool, pick, note} = await lmOpen();
        L.ground = new Set();
        const storey = n => qa("#studioLots [data-lm-level]").find(b => +b.dataset.lmLevel === n).click();
        tool("room"); drag([8.5, 4.5], [17.5, 13.5]);
        tool("things"); await until(() => q("#lmThing"), "the things list");
        eq(q("#lmThing").value, "Base/00000001/20", "a door is still the first one chosen");
        eq(q("#lmThing optgroup").label, "Stairs", "stairs have a group of their own");
        pick("Base/00000011/210"); L.thingDir = 0; click(12.5, 7.5);
        ok(/need a floor upstairs/.test(note()) && !L.things.length, "no floor upstairs yet: " + note());
        storey(1); tool("room"); drag([8.5, 4.5], [17.5, 13.5]);
        const before = StudioLots.price();
        tool("things"); await until(() => q("#lmThing"), "the things list upstairs"); pick("Base/00000011/210"); click(12.5, 7.5);
        ok(/Choose Ground floor first/.test(note()) && !L.things.length, "not from upstairs: " + note());
        storey(0); tool("things"); await until(() => q("#lmThing"), "the things list again"); L.thingDir = 0;
        click(12.5, 11.5);
        ok(!L.things.length, "not through the wall in front");
        click(12.5, 7.5);
        eq([L.things.length, StudioLots.thingTiles(L.things[0])], [1, [[12, 7], [12, 6], [12, 8], [12, 9], [12, 10]]], "five tiles on the ground floor, climbing to the street: " + note());
        eq(q("#lmWalk").textContent, "1 room has no door yet. Add doors with Things.", "stairs reach the upstairs room, but the house still needs a door");
        ok(StudioLots.price() <= before, "the floor over the steps isn't paid for");
        eq(StudioLots.planOut().things, [["Base/00000011/210", L.d - 1 - 7, L.w - 1 - 12, 0, 0]], "sent as any thing");
        storey(1); tool("things"); await until(() => q("#lmThing"), "the things list upstairs again"); pick("Base/00000001/40");
        click(12.5, 9.5); click(12.5, 11.5);
        ok(L.things.length === 1 && /already on that tile/.test(note()), "nothing goes over the steps or where they arrive: " + note());
        L.up[1].tiles.delete("12,11");
        ok(StudioLots.roomChecks().includes("The stairs have no floor upstairs to arrive on."), "and it's said if that floor goes: " + StudioLots.roomChecks().join(" "));
      });
      await lmClose();
    });
    await check("8.45: things by their Buy mode names, groups and prices, and what moving in costs", async () => {
      const offer = {tested: true, things: [{key: "Base/00000001/20", kind: "door", name: "Slab Door", what: "Door value", cost: 80}, {key: "Base/00000001/40", kind: "thing", name: "Dialectric Range", what: "Stove cheap", group: "Appliances", cost: 1400},
                                            {key: "Base/00000001/41", kind: "thing", name: "Club Sofa", what: "Sofa club", group: "Comfort", cost: 1450}, {key: "Base/00000001/42", kind: "thing", name: "Oddment"}]};
      const worth = {land: 2900, building: 1000, things: 1400, move_in: 5100};
      await lmWith({"/api/studio/lots/things.json": () => offer, "/api/studio/lots/preview": () => ({picture: "", ground: [], worth})}, async () => {
        const {L, drag, click, tool, pick} = await lmOpen();
        L.ground = new Set(); drag([8.5, 4.5], [11.5, 7.5]);
        tool("things"); await until(() => q("#lmThing"), "the things list");
        eq(qa("#lmThing optgroup").map(g => [g.label, g.children.length]), [["Doors", 1], ["Appliances", 1], ["Comfort", 1], ["Everything else", 1]], "Buy mode's groups, the rest last");
        eq(q('#lmThing option[value="Base/00000001/40"]').textContent, "Dialectric Range, §1,400", "its name and price");
        pick("Base/00000001/40"); click(9.5, 5.5); eq(L.things.length, 1, "placed");
        await until(() => q("#lmWorth"), "what it costs to move in");
        L.worth = {move_in: 9, land: 9, things: 0}; q("#lmUndoStep").click(); await sleep(20);
        eq(q("#lmWorth")?.textContent, "Working it out…", "not the old figure after Undo (721)"); q("#lmRedoStep").click(); await until(() => /§/.test(q("#lmWorth")?.textContent || ""), "the new one");
        L.worthTested = false; drag([20.5, 4.5], [20.5, 4.5]); await until(() => /land alone/.test(q("#lmWorth")?.textContent || ""), "the land alone until it's tested");
        ok(/^§2,900/.test(q("#lmWorth").textContent), q("#lmWorth").textContent);
        L.worthTested = true; tool("floor"); drag([21.5, 6.5], [21.5, 6.5]);
        await until(() => /^§5,100, §1,400 of it for things/.test(q("#lmWorth")?.textContent || ""), "then all of it: " + q("#lmWorth")?.textContent);
      });
      await lmClose();
    });
    await check("8.45: a second and third storey upstairs, with stairs between them", async () => {
      const line = [[0, 0, 0], [-1, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0], [1, 0, 1], [2, 0, 1], [3, 0, 1], [4, 0, 1]];
      const offer = {tested: true, things: [{key: "Base/00000011/210", kind: "stairs", name: "Straight stairs", parts: line.map(p => p.slice(0, 2)), storeys: line.map(p => p[2]), dir: 4}]};
      await lmWith({"/api/studio/lots/things.json": () => offer}, async () => {
        const {L, drag, click, tool, note, cv} = await lmOpen();
        L.ground = new Set();
        const names = () => qa("#studioLots [data-lm-level]").map(b => b.textContent), storey = n => qa("#studioLots [data-lm-level]").find(b => +b.dataset.lmLevel === n).click();
        eq(names(), ["Ground floor", "Upstairs"], "two to start with");
        for (const lev of [0, 1, 2, 3]) { storey(lev); tool("room"); drag([8.5, 4.5], [17.5, 13.5]); eq(L.up[lev].tiles.size, 100, "a floor on storey " + lev + ": " + note()); }
        eq(names(), ["Ground floor", "Upstairs", "Second storey up", "Third storey up"], "each offered once there's one under it");
        for (const [lev, x] of [[0, 9.5], [1, 11.5], [2, 9.5]]) { storey(lev); tool("things"); await until(() => q("#lmThing"), "the things list"); L.thingDir = 0; click(x, 7.5); eq(L.things.length, lev + 1, "stairs up from " + lev + ": " + note()); }
        storey(3); tool("things"); await until(() => q("#lmThing"), "the things list"); click(14.5, 7.5); ok(/none over this one/.test(note()) && L.things.length === 3, "none from the top: " + note());
        tool("roof"); drag([20.5, 4.5], [23.5, 8.5]); ok(/Upstairs, a roof goes over the storey below's rooms or floors\. Drag only over those/.test(note()) && !L.roofs.length, "(1277) the storey below, not the ground floor: " + note()); storey(3);
        eq(q("#lmWalk").textContent, "1 room has no door yet. Add doors with Things.", "stairs reach all three");
        const out = StudioLots.planOut();
        eq([...new Set(out.floors.map(f => f[3] || 0))].sort(), [0, 1, 2, 3], "each storey sent by its number");
        const n = L.up.map(u => u.tiles.size); StudioLots.fromLot(JSON.parse(JSON.stringify(out))); eq(L.up.map(u => u.tiles.size), n, "a kept lot opens with them");
        cv().dispatchEvent(new KeyboardEvent("keydown", {key: "PageDown", bubbles: true})); eq(L.level, 2, "Page Down goes down one");
        L.up[1].tiles.clear(); L.up[1].segs.clear(); drag([20.5, 4.5], [20.5, 4.5]);
        ok(/over nothing/.test(q("#lmAdrift")?.textContent || ""), "and it's said when the one below goes");
      });
      await lmClose();
    });
    await check("8.45: sheds and mansards on the plan", async () => {
      const {L, drag, tool, note} = await lmOpen();
      L.ground = new Set();
      const shape = v => { const s = q("#lmRoofShape"); s.value = v; s.dispatchEvent(new Event("change", {bubbles: true})); };
      eq(q("#lmRoofShape").options.length, 8, "eight shapes");
      shape("mansard"); tool("roof"); drag([8.5, 4.5], [13.5, 12.5]);
      ok(/at least 7 tiles each way/.test(note()) && !L.roofs.length, "a mansard needs 7 tiles each way: " + note());
      drag([8.5, 4.5], [14.5, 12.5]); eq(L.roofs.map(r => r[4]), ["mansard"], "7 by 9 is enough");
      shape("shed2"); drag([17.5, 4.5], [19.5, 12.5]);
      eq(StudioLots.planOut().roofs[1].slice(4), ["shed2"], "a shed goes out by its name");
      eq(StudioLots.shedLines(L.roofs[1]), [[[20, 4], [20, 13], true]], "deeper than wide: high at the right");
      eq(StudioLots.shedLines([3, 4, 9, 6, "shed"]), [[[3, 4], [10, 4], true]], "wider than deep: high at the back");
      await lmClose();
    });
    await check("8.45: a house on a foundation, with its porch, porch steps, price and checks", async () => {
      const offer = {tested: true, things: [{key: "steps", kind: "steps", name: "Porch steps"}, {key: "Base/00000001/40", kind: "thing", name: "Fridge cheap"}, {key: "Base/00000001/20", kind: "door", name: "Door value"}]};
      await lmWith({"/api/studio/lots/things.json": () => offer}, async () => {
        const {L, drag, click, tool, pick, note} = await lmOpen();
        L.ground = new Set();
        const base = v => { const s = q("#lmBase"); s.value = v; s.dispatchEvent(new Event("change", {bubbles: true})); };
        base("brick");
        ok(/under the rooms you draw/.test(note()), "nothing to raise yet: " + note());
        tool("room"); drag([8.5, 4.5], [17.5, 11.5]);
        const flat = (L.base = "", StudioLots.price()); L.base = "brick";
        eq(StudioLots.price() - flat, 80 * 4, "§4 a tile, its brick sides free");
        L.base = "2cd905d3"; eq(StudioLots.price() - flat, 80 * 4 + 36 * 5, "a wall covering's cost for each side"); L.base = "brick";
        tool("floor"); drag([10.5, 12.5], [15.5, 13.5]); drag([3.5, 16.5], [4.5, 16.5]);
        eq(StudioLots.raised().size, 80 + 12, "the porch rises with the house, a floor on its own doesn't");
        ok(/no porch steps yet/.test(q("#lmWalk").textContent), "the walk check asks for steps: " + q("#lmWalk").textContent);
        tool("things"); await until(() => q("#lmThing"), "the things list");
        pick("steps"); eq(q("#lmThingFace").textContent, "Down to the street", "which way they go down");
        click(12.5, 16.5); ok(/against the edge/.test(note()) && !L.things.length, "not out on the grass: " + note());
        click(8.5, 12.5); ok(/out of a wall/.test(note()) && !L.things.length, "not out of the house's wall: " + note());
        click(16.5, 12.5); eq(L.things.length, 0, "nor with half of them off the porch's side: " + note());
        click(12.5, 14.5);
        eq([L.things.length, StudioLots.thingTiles(L.things[0])], [1, [[12, 14], [13, 14]]], "two tiles wide against the porch: " + note());
        click(12.5, 14.5); ok(/already/.test(note()) && L.things.length === 1, "not twice: " + note());
        pick("Base/00000001/40"); click(12.5, 15.5); ok(/already/.test(note()) && L.things.length === 1, "nothing at their foot: " + note());
        const out = StudioLots.planOut();
        eq([out.foundation, out.steps, out.things], ["brick", [[L.d - 1 - 14, L.w - 1 - 12, 0]], undefined], "sent on their own, not as a thing");
        eq(q("#lmThings").textContent, "1 set of porch steps", "Things placed");
        ok(!/porch steps yet/.test(q("#lmWalk").textContent), "the walk check has its steps");
        pick("Base/00000001/20"); click(8.2, 8.5);
        ok(StudioLots.roomChecks().some(x => /opens off the edge of the foundation/.test(x)), "a door with no porch outside it: " + StudioLots.roomChecks().join(" "));
        L.up[0].tiles.delete("9,6");
        ok(StudioLots.roomChecks().some(x => /1 tile in a room has no floor/.test(x)), "a room's missing floor");
        base(""); eq([L.base, L.things.some(t => t.key === "steps"), "foundation" in StudioLots.planOut()], ["", false, false], "None takes the steps too");
        q("#lmUndoStep").click(); eq([L.base, L.things.filter(t => t.key === "steps").length], ["brick", 1], "Undo brings both back");
        const kept = JSON.parse(JSON.stringify(StudioLots.planOut())), was = L.things.find(t => t.key === "steps");
        StudioLots.fromLot(kept); const back = L.things.find(t => t.key === "steps");
        eq([L.base, back.x, back.y, back.dir], ["brick", was.x, was.y, was.dir], "a kept lot opens with them where they were");
      });
      await lmClose();
    });
    await check("8.37 controls: erasing behind a window takes the window with its wall", async () => {
      await lmWith({"/api/studio/lots/things.json": () => LM_OFFER}, async () => {
        const {L, drag, click, tool, pick} = await lmOpen();
        drag([12.5, 12.5], [15.5, 14.5]);
        tool("things"); await until(() => q("#lmThing"), "the things list");
        pick("Base/00000001/30"); click(12.2, 13.5);
        eq(L.things.map(t => StudioLots.wallKey(t)), ["12,13,v"], "a window on the room's left wall");
        tool("erase"); drag([11.5, 13.5], [11.5, 13.5]);
        ok(!L.segs.has("12,13,v"), "the tile behind it erased, and its wall");
        eq(L.things.length, 0, "the window goes too, not left in mid-air");
      });
      await lmClose();
    });
    await check("8.37 controls: erasing the room under an upstairs says the upstairs is over nothing", async () => {
      const {L, drag, tool} = await lmOpen();
      drag([12.5, 12.5], [15.5, 14.5]);
      q('#studioLots [data-lm-level="1"]').click(); drag([12.5, 12.5], [15.5, 14.5]);
      ok(L.up[1].tiles.size === 12 && !q("#lmAdrift"), "an upstairs room over it, nothing said");
      q('#studioLots [data-lm-level="0"]').click(); tool("erase"); drag([12.5, 12.5], [15.5, 14.5]);
      eq(q("#lmAdrift")?.textContent, "12 floor tiles and 14 walls upstairs are over nothing. Build under them, or erase them.", "the facts say so");
      await lmClose();
    });
    await check("8.37 controls: Turn and R show which way the next thing faces", async () => {
      await lmWith({"/api/studio/lots/things.json": () => LM_OFFER}, async () => {
        const {L, cv, tool, pick} = await lmOpen();
        tool("things"); await until(() => q("#lmThing"), "the things list");
        pick("Base/00000001/40");
        eq(q("#lmThingFace")?.textContent, "Faces the street", "the way it faces, by Turn");
        q("#lmThingTurn").click();
        eq(q("#lmThingFace")?.textContent, "Faces left", "Turn shows the new way at once");
        key("r", cv());
        eq([q("#lmThingFace")?.textContent, L.thingDir], ["Faces the back", 4], "and so does R");
      });
      await lmClose();
    });
    await check("8.37 controls: the Lot maker's columns stay where they were scrolled after an edit", async () => {
      const st = document.createElement("style");
      st.textContent = "#studioLots .lm-side { max-height: 240px; }";
      document.head.append(st);
      try {
        const {drag} = await lmOpen();
        const side = q("#studioLots .lm-side"); side.scrollTop = 150;
        const was = side.scrollTop;
        ok(was > 0, "the left column scrolls");
        drag([12.5, 12.5], [15.5, 14.5]);
        eq(q("#studioLots .lm-side").scrollTop, was, "still scrolled after drawing a room");
      } finally { st.remove(); }
      await lmClose();
    });
    await check("8.37 controls: with Mark a length waiting, a click on the plan moves an end, a drag moves the picture (8.42), and nothing is drawn", async () => {
      const {L, cv, drag} = await lmOpen(), G = StudioLots.guide;
      Object.assign(G, {img: Object.assign(document.createElement("canvas"), {width: 50, height: 50}), name: "plan.png", picks: [[5, 5], [10, 5]]});
      try {
        drag([9.5, 6.5], [9.5, 6.5]);
        eq(L.segs.size, 0, "no room drawn");
        ok(G.picks.length === 2 && Math.abs(G.picks[1][0] - 9.5) < 0.01 && Math.abs(G.picks[1][1] - 6.5) < 0.01 && G.picks[0][0] === 5, "the nearer end moved: " + JSON.stringify(G.picks));
        const near = (a, b) => Math.abs(a - b) < 0.02, x0 = G.x, y0 = G.y;
        drag([9.5, 6.5], [12.5, 8.5]);
        ok(near(G.x, x0 + 3) && near(G.y, y0 + 2) && near(G.picks[0][0], 8) && near(G.picks[1][0], 12.5) && L.segs.size === 0, "a drag moves the picture and its marks: " + JSON.stringify([G.x, G.y, G.picks]));
        q('#lmGuide [data-lm-tool="move"]').click();
        eq([L.tool, cv().classList.contains("lm-grab"), /arrow keys/.test(q("#lmPlanNote").textContent)], ["move", true, true], "Move picture beside the picture's buttons");
        drag([12.5, 8.5], [9.5, 6.5]);
        ok(near(G.x, x0) && near(G.y, y0), "Move picture drags it even while a length waits: " + JSON.stringify([G.x, G.y]));
        key("ArrowRight", cv());
        ok(near(G.x, x0 + 0.25), "an arrow key nudges it");
        q("#lmUndoStep").click();
        ok(near(G.x, x0) && near(G.picks[0][0], 5), "Undo puts it and its marks back");
        const side = q("#studioLots .lm-side");
        ok(side.scrollWidth <= side.clientWidth, `the left column fits its width (${side.scrollWidth} in ${side.clientWidth})`);
      } finally { G.picks = null; G.img = null; L.tool = "room"; }
      await lmClose();
    });
    await check("8.43: a new lot starts clean, and is never kept over the lot before it", async () => {
      const kept = []; let answer = null, ids = 0;
      await lmWith({"/api/studio/lots/keep": b => { kept.push(b); const r = {id: b.id || "00000000000000a" + ++ids, saved: 1}; return kept.length === 1 ? new Promise(done => { answer = () => done(r); }) : r; },
                    "/api/studio/lots/area": () => ({area: [2, 2, 28, 17], ground: []})}, async () => {
        const {L, drag} = await lmOpen(), G = StudioLots.guide;
        L.name = "First"; drag([12.5, 12.5], [15.5, 14.5]);
        const pic = document.createElement("canvas"); pic.width = pic.height = 60;
        await StudioLots.guideFrom(pic, "First plan"); G.found = []; G.said = "Read"; G.box = [0, 0, 9, 9];
        q("#lmHome").click();
        await until(() => answer, "the first lot sent to be kept");
        q('#studioLots [data-lm-start="empty"]').click();
        eq([L.name, L.hist.length, L.segs.size, G.img, G.found, G.said, G.box, L.planId], ["", 0, 0, null, null, "", null, ""], "nothing of the first lot");
        ok(q("#lmUndoStep").disabled, "and nothing to undo");
        drag([5.5, 5.5], [7.5, 7.5]);
        answer();
        await until(() => kept.length > 1 && L.planId, "the second lot kept");
        ok(!kept[1].id && L.planId === "00000000000000a2", "as a lot of its own: " + JSON.stringify([kept.map(k => k.id), L.planId]));
      });
      await lmClose();
    });
    await check("8.43: a lot whose picture is drawn again while it's being kept isn't kept twice", async () => {
      const kept = [];
      await lmWith({"/api/studio/lots/keep": b => { kept.push(b.id || ""); StudioLots.state.seq++; return {id: "00000000000000b1", saved: 1}; }}, async () => {
        const {L, drag} = await lmOpen();
        drag([12.5, 12.5], [15.5, 14.5]);
        await until(() => kept.length === 1 && L.planId, "kept once, and its number remembered");
        drag([5.5, 5.5], [7.5, 7.5]);
        await until(() => kept.length === 2, "kept again");
        eq(kept[1], "00000000000000b1", "as the same lot");
      });
      await lmClose();
    });
    await check("8.43: a plan's sizes read after its picture was changed are left alone, and Enter marks a length", async () => {
      let answer = null;
      await lmWith({"/api/studio/lots/planread": () => new Promise(done => { answer = () => done({rooms: []}); })}, async () => {
        const {L, cv} = await lmOpen(), G = StudioLots.guide, pic = () => Object.assign(document.createElement("canvas"), {width: 60, height: 60});
        await StudioLots.guideFrom(pic(), "One"); q("#lmGuideFind").click();
        await until(() => answer, "the plan being read");
        await StudioLots.guideFrom(pic(), "Two");
        ok(!G.busy, "the new picture can be read at once");
        answer(); await sleep(100);
        eq([G.name, G.said, G.found, G.picks], ["Two", "", null, null], "the answer for the first picture isn't put on the second");
        q("#lmGuideScale").click();
        for (const k of ["ArrowRight", "Enter", "ArrowRight", "ArrowRight", "Enter"]) { cv().focus(); key(k, cv()); }
        ok(G.picks?.length === 2 && Math.abs(G.picks[1][0] - G.picks[0][0] - 2) < 0.01 && L.segs.size === 0, "both ends marked and nothing drawn: " + JSON.stringify([G.picks, L.segs.size]));
      });
      await lmClose();
    });
    await check("8.37 controls: Undo goes to the storey it changes", async () => {
      const {L, cv, drag} = await lmOpen();
      drag([12.5, 12.5], [15.5, 14.5]);
      q('#studioLots [data-lm-level="1"]').click(); drag([12.5, 12.5], [15.5, 14.5]);
      q('#studioLots [data-lm-level="0"]').click();
      key("z", cv(), {ctrlKey: true});
      eq([L.level, L.up[1].segs.size, L.up[0].segs.size > 0], [1, 0, true], "Undo shows the upstairs, its room taken away");
      key("y", cv(), {ctrlKey: true});
      eq([L.level, L.up[1].segs.size > 0], [1, true], "Redo puts it back there");
      await lmClose();
    });
    await check("8.37 Lot maker editing: Select, one thing a click with Erase, the preview, clipped drags, zoom, keys, Paint's choice, size in Undo and the picker", async () => {
      const {L, cv, drag, click, tool, note, at} = await lmOpen();
      tool("room"); drag([12.5, 12.5], [15.5, 14.5]);
      const walls = L.segs.size;
      eq(walls, 14, "a 4 by 3 room");
      // (item 39) Select: a click on a wall picks it up; Delete takes only it; Undo puts it back
      tool("select"); click(12.5, 12.05); cv().dispatchEvent(new PointerEvent("pointerup", at(12.5, 12.05)));
      eq(L.sel && L.sel.kind, "wall", "a click near a wall picks up the wall");
      cv().focus(); key("Delete", cv());
      eq(L.segs.size, walls - 1, "Delete takes only that wall");
      key("z", cv(), {ctrlKey: true}); eq(L.segs.size, walls, "and Undo puts it back");
      // (dragging the room's bottom edge down a tile: its sides grow and the floor with it)
      const floors = L.tiles.size;
      drag([13.5, 15.02], [13.5, 16.02]);
      eq([L.segs.has("12,16,h"), L.segs.has("12,15,h"), L.tiles.size], [true, false, floors + 4], "a room's edge dragged out: the room is a tile deeper");
      key("z", cv(), {ctrlKey: true}); eq(L.tiles.size, floors, "Undo takes it back");
      // (Erase: a click takes the one nearest thing; a drag still an area)
      tool("erase"); drag([13.5, 12.05], [13.5, 12.05]);
      eq([L.segs.size, L.tiles.size], [walls - 1, floors], "a click with Erase takes one wall, not the floor or the rest");
      key("z", cv(), {ctrlKey: true});
      // (item 40) a drag partly into the street is clipped, not refused; the preview says the size
      tool("floor"); cv().dispatchEvent(new PointerEvent("pointerdown", at(20.5, 17.5))); cv().dispatchEvent(new PointerEvent("pointermove", at(21.5, 22.5)));
      ok(L.drag && /left|tiles/.test(note()) || L.drag, "dragging");
      cv().dispatchEvent(new PointerEvent("pointerup", at(21.5, 22.5)));
      ok(L.tiles.has("20,18") && !L.tiles.has("20,19") && /left/.test(note()), "the floor dragged into the street is laid on the clear part, and says the rest was left: " + note());
      // (item 41) the wheel zooms round the pointer; Fit goes back
      cv().dispatchEvent(new WheelEvent("wheel", {...at(14, 14), deltaY: -100, cancelable: true}));
      ok(L.zoom > 1, "the wheel zooms in");
      q("#lmFit").click(); eq(L.zoom, 1, "Fit shows the whole lot");
      // (item 43) number keys for tools, Page Up for upstairs, arrows and Enter draw a wall
      cv().focus(); key("3", cv()); eq(L.tool, "wall", "3 is the Wall tool (its tip says so)");
      ok(/\(3\)/.test(q('#studioLots [data-lm-tool="wall"]').title), "the tip names its key");
      key("PageUp", cv()); eq(L.level, 1, "Page Up goes upstairs"); key("PageDown", cv()); eq(L.level, 0, "Page Down back down");
      const before = L.segs.size;
      key("ArrowLeft", cv()); L.cur = [5, 5];
      key("Enter", cv()); key("ArrowRight", cv()); key("ArrowRight", cv()); key("Enter", cv());
      eq(L.segs.size, before + 2, "Enter, two arrows and Enter draw a wall two tiles long");
      // (Paint: walls only leaves the floor as it was)
      tool("paint"); const sel = q("#lmPaintWhat"); sel.value = "walls"; sel.dispatchEvent(new Event("change", {bubbles: true}));
      L.floor = "other001"; click(13.5, 13.5);
      ok(![...L.tiles.values()].includes("other001"), "Walls only paints no floor");
      // (item 42) the picker: Choose… opens it with the game's groups; a click chooses
      Object.assign(L, {walls: [{guid: "aaaa0001", name: "Stripes", cost: 5, group: "wallpaper"}, {guid: "aaaa0002", name: "Red brick", cost: 9, group: "brick"}]});
      tool("room");
      q('[data-lm-pick="wall"]').click();
      await until(() => q("#lmPicker"), "the picker");
      eq(qa("#lmPicker [data-lm-pgroup]").map(b => b.textContent).join(","), "All,Wallpaper,Brick", "the game's own groups");
      const f = q("#lmPickFind"); f.value = "brick"; f.dispatchEvent(new Event("input", {bubbles: true}));
      eq(qa("#lmPicker [data-lm-pguid]").map(b => b.dataset.lmPguid).join(), "aaaa0002", "Find narrows it");
      f.value = "brick red"; f.dispatchEvent(new Event("input", {bubbles: true}));
      eq(qa("#lmPicker [data-lm-pguid]").length, 1, "the words in any order (718)");
      q('#lmPicker [data-lm-pgroup="wallpaper"]').click();
      ok(/1 match in the other groups/.test(q("#lmPicker").textContent), "a group with none says there's one elsewhere");
      [...qa('#lmPicker [data-lm-pgroup=""]')].at(-1).click();
      eq(qa("#lmPicker [data-lm-pguid]").length, 1, "and shows it");
      q('#lmPicker [data-lm-pguid="aaaa0002"]').click();
      eq([L.wall, !!q("#lmPicker")], ["aaaa0002", false], "a click chooses it and closes the picker");
      await lmClose();
    });
    await check("8.37 controls: the plan stays put while a drag is going, and a drag ends when the mouse button is let go outside", async () => {
      let answered = 0;
      await lmWith({"/api/studio/lots/preview": () => { answered++; return {picture: ""}; }}, async () => {
        const {L, cv, at, drag} = await lmOpen();
        drag([12.5, 12.5], [15.5, 14.5]);
        const n = answered, c = cv();
        c.dispatchEvent(new PointerEvent("pointerdown", at(18.5, 12.5)));
        ok(L.drag, "a drag started");
        await until(() => answered > n, "the tracker's answer to the room, mid-drag");
        await sleep(80);
        ok(cv() === c && L.drag, "the same plan, the drag still going");
        c.dispatchEvent(new PointerEvent("pointermove", at(20.5, 14.5, {pointerType: "mouse", buttons: 0})));
        eq(L.drag, null, "a mouse move with no button held ends the drag");
      });
      await lmClose();
    });
    await check("8.37 controls: Escape and Tab stay in the Lot maker when it's open over the Map", async () => {
      openMap();
      await until(() => mapOpen(), "the map");
      StudioLots.open({});
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker over the Map");
      const items = qa('#studioLots a[href], #studioLots button:not([disabled]), #studioLots input:not([disabled]):not([type=hidden]), #studioLots select:not([disabled]), #studioLots textarea:not([disabled]), #studioLots [tabindex]:not([tabindex="-1"])')
        .filter(el => el.getClientRects().length && !el.closest("[hidden], [inert]"));
      const last = items[items.length - 1];
      last.focus(); key("Tab", last);
      ok(q("#studioLots").contains(document.activeElement), "Tab from the last control goes round the Lot maker, not to the Map behind: " + (document.activeElement?.id || document.activeElement?.tagName));
      key("Escape", q("#lmPlan") || q("#studioLots")); await sleep(80);
      ok(q("#studioLots") && mapOpen(), "(8.37, item 51) the first Esc closes neither the Lot maker nor the Map behind it");
      key("Escape", q("#lmPlan") || q("#studioLots"));
      await until(() => !q("#studioLots"), "(8.40) a second Esc closes the Lot maker");
      ok(mapOpen(), "and leaves the Map open behind it");
      closeMap();
      await until(() => !mapOpen(), "the map closed");
    });
    await check("8.37 making things: one card an item with its ages, one colour picker, slider numbers, the Lot maker's start and its kept picture", async () => {
      q("#makerBtn").click();
      await until(() => q("#studioMaker") && typeof StudioMaker?.cards === "function" && window.StudioColour && window.StudioSliders, "Make for the game");
      {   // (item 47) the same clothes for three ages: one card, the adult's first, its ages inside it
        const list = [{key: "1", label: "Polo, red", for: "women", file: "", what: "top", age: "teen", who: "teen girls"},
                      {key: "2", label: "Polo, red", for: "women", file: "", what: "top", age: "adult", who: "women"},
                      {key: "3", label: "Polo, red", for: "men", file: "", what: "top", age: "adult", who: "men"},
                      {key: "4", label: "Polo, red", for: "women", file: "", what: "top", age: "elder", who: "elder women"},
                      {key: "5", label: "Lipstick", who: "everyone", file: "", what: "lipstick"}];
        const got = StudioMaker.cards(list);
        eq(got.map(c => c.first.key).join(","), "2,3,5", "one card an item: women's, men's and the lipstick");
        eq(got[0].ages.map(a => a.age).join(","), "teen,adult,elder", "its ages inside it, youngest first");
        const box = document.createElement("ul"); box.innerHTML = StudioMaker.itemCard(got[0]);
        eq([...box.querySelectorAll(".mk-ages [data-mk-item]")].map(b => b.dataset.mkItem + ":" + b.dataset.mkPick).join(","), "1:0,2:1,4:3", "each age starts from its own item");
        ok(/women/.test(box.querySelector(".mk-item small").textContent) && !/teen/.test(box.querySelector(".mk-item small").textContent), "the card says who it's for, not one age");
      }
      {   // (item 48) the colour picker: a code typed moves the colour box; the last colours kept as swatches
        const host = document.createElement("div"); host.id = "studioCpTest"; document.body.append(host);
        try {
          localStorage.removeItem("s2t-studio-colours");
          host.innerHTML = StudioColour.field("cpT", "#3a5fcd", "Colour") + `<span id="cpSw"></span>`;
          const moved = [], set = [], off = StudioColour.wire(host, (id, c) => moved.push(c), (id, c) => set.push(c));
          const code = host.querySelector("[data-colour-code]");
          code.value = "#12AB34"; code.dispatchEvent(new Event("input", {bubbles: true}));
          eq(host.querySelector("#cpT").value, "#12ab34", "a typed colour code moves the colour box");
          code.value = "zz"; code.dispatchEvent(new Event("input", {bubbles: true}));
          ok(code.classList.contains("bad") && set.length === 1, "a code that isn't one is marked, and changes nothing");
          const cb = host.querySelector("#cpT"); cb.value = "#ff0000"; cb.dispatchEvent(new Event("input", {bubbles: true}));
          eq(moved.join(), "#ff0000", "the colour box tells the tool as it moves");
          cb.dispatchEvent(new Event("change", {bubbles: true}));
          eq(StudioColour.recent().slice(0, 2).join(), "#ff0000,#12ab34", "the last colours kept, newest first");
          q("#cpSw").innerHTML = StudioColour.swatches("cpT");
          q('#cpSw [data-colour-swatch="#12ab34"]').click();
          eq(cb.value + " " + set[set.length - 1], "#12ab34 #12ab34", "a swatch sets the colour");
          off();
        } finally { host.remove(); localStorage.removeItem("s2t-studio-colours"); }
      }
      {   // (item 49) a number beside every Studio slider, and a double-click puts it back
        const host = document.createElement("div"); host.id = "studioSlTest";
        host.innerHTML = `<input type="range" id="slT" min="0" max="100" value="40">`; document.body.append(host);
        try {
          await until(() => host.querySelector(".sl-num"), "the slider's number");
          const r = host.querySelector("#slT"), seen = [];
          r.addEventListener("change", () => seen.push(r.value));
          r.value = 75; r.dispatchEvent(new Event("input", {bubbles: true}));
          eq(host.querySelector(".sl-num").textContent, "75", "the number follows the slider");
          r.dispatchEvent(new MouseEvent("dblclick", {bubbles: true}));
          eq(r.value + " " + host.querySelector(".sl-num").textContent + " " + seen.join(), "40 40 40", "a double-click puts it back, told to the tool as a change");
        } finally { host.remove(); }
      }
      q("#mkClose").click();
      await until(() => !q("#studioMaker"), "Make for the game closed");
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      ok(!q('#studioLots [data-lm-start="mine"], #studioLots [data-lm-start="shared"]') && !q("#studioLots .mk-status.no"), "(item 35) no Later cards");
      ok(q("#lmOpenShared") && /shared file/.test(q("#lmOpenShared").textContent), "Open a shared file is there to see");
      {   // (item 35) the floor plan picture kept with the lot, and given back
        const blob = new Blob([new Uint8Array([1, 2, 3])], {type: "image/png"});
        ok(await StudioLotKeep.put("testlot01", {blob, name: "Plan", x: 1.5, y: 2, s: 0.05, alpha: 0.6}), "kept");
        const back = await StudioLotKeep.get("testlot01");
        eq([back?.name, back?.x, back?.s, back?.alpha, back?.blob?.size].join(), "Plan,1.5,0.05,0.6,3", "and read back");
        ok(!await StudioLotKeep.put("../x", {blob}), "an id that isn't one is refused");
        await StudioLotKeep.forget("testlot01");
        ok(!await StudioLotKeep.get("testlot01"), "and forgotten");
      }
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "the Lot maker closed");
    });
    await check("audit 20 Dec: the Lot maker keeps the last change on All ways to start, and Carry on never asks to start again", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}, {kind: "home", width: 20, depth: 20}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: true, roomsTested: true});
      const realFetch = window.fetch, realAsk = window.ask, kept = [], asked = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u) === "/api/studio/lots/keep") { const b = JSON.parse(o.body); kept.push(b); return reply({id: b.id || "aaaaaaaaaaaaaaaa", saved: 1}); }
        if (String(u) === "/api/studio/lots/plan") return reply({lot: {kind: "home", width: 20, depth: 20, name: "Small", description: "", plan: {walls: [], floors: [[11, 11, "8d5b8978"]], roofs: [], things: []}}});
        if (String(u).startsWith("/api/studio/lots/start.json")) return reply({plans: [...(kept.length ? [{id: "aaaaaaaaaaaaaaaa", name: "", kind: "home", width: 30, depth: 30, saved: 2, walls: 10}] : []),
                                                                                  {id: "bbbbbbbbbbbbbbbb", name: "Small", kind: "home", width: 20, depth: 20, saved: 1, walls: 0}], made: [], next: 1});
        return realFetch(u, o, ...a);
      };
      window.ask = async o => { asked.push(askText(o)); return false; };
      try {
        const L = StudioLots.state, cv = () => q("#lmPlan");
        q('#studioLots [data-lm-start="empty"]').click();
        await until(() => q("#lmPlan") && L.pt, "the plan");
        q('#studioLots [data-lm-size="30x30"]').click();
        const at = (x, y) => { const r = cv().getBoundingClientRect(); return {bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * L.pt, clientY: r.top + (y + 1) * L.pt}; };
        cv().dispatchEvent(new PointerEvent("pointerdown", at(12.5, 12.5))); cv().dispatchEvent(new PointerEvent("pointermove", at(15.5, 14.5))); cv().dispatchEvent(new PointerEvent("pointerup", at(15.5, 14.5)));
        L.plans = [];
        q("#lmHome").click();   // (at once: before the 1.5 s keep)
        await until(() => kept.length, "the room kept on going back to the start");
        eq(kept[0].lot.width, 30, "the lot as it was");
        await until(() => q('[data-lm-plan="aaaaaaaaaaaaaaaa"]'), "the lot just kept listed under Lots you're making (it wasn't until the Lot maker opened again)");
        await until(() => q('[data-lm-plan="bbbbbbbbbbbbbbbb"]'), "the other lot listed");
        q('[data-lm-plan="bbbbbbbbbbbbbbbb"]').click();
        await until(() => L.planId === "bbbbbbbbbbbbbbbb" || asked.length, "the other lot open");
        eq([asked.length, L.w, L.d], [0, 20, 20], "at its own size, nothing asked");
      } finally { window.fetch = realFetch; window.ask = realAsk; }
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× to close it");
    });

    await check("(8.35) the Lot maker: a lot that couldn't be kept says so and asks before closing, Delete names the lot, Esc in a box leaves the box", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: true, roomsTested: true});
      const realFetch = window.fetch, realAsk = window.ask, asked = [];
      let fail = true;
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u) === "/api/studio/lots/keep") return reply(fail ? {error: "Couldn't keep this lot: the disk is full. Try again."} : {id: "cccccccccccccccc", saved: 1});
        if (String(u) === "/api/studio/lots/forget") return reply({ok: true});
        if (String(u) === "/api/studio/lots/check") return reply({ok: true, resources: 12, size: 20480, next: "cx_00012.package", problems: []});
        if (String(u) === "/api/studio/lots/put") return reply({file: "cx_00012.package"});
        if (String(u).startsWith("/api/studio/lots/start.json")) return reply({plans: [{id: "dddddddddddddddd", name: "Rose Cottage", kind: "home", width: 30, depth: 30, saved: 1, walls: 4}], made: [], next: 1, tested: true, rooms_tested: true,
                                                                                  sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}], floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], roofs: []});
        return realFetch(u, o, ...a);
      };
      window.ask = async o => { const m = askText(o); asked.push(m); return /in the lot bin\?/.test(m); };   // (Yes to Put, No to closing)
      const toastOf = re => qa("#toast .toast").find(x => re.test(x.textContent));
      try {
        const L = StudioLots.state, cv = () => q("#lmPlan");
        q('#studioLots [data-lm-start="empty"]').click();
        await until(() => q("#lmPlan") && L.pt, "the plan");
        q('#studioLots [data-lm-size="30x30"]').click();
        eq(q('#studioLots a[href="https://modthesims.info/d/690428/"]')?.textContent, "Body Shop Installer for Legacy Collection", "a named link, no page number");
        const nm = q("#lmName");
        nm.focus(); key("Escape", nm);
        ok(q("#studioLots") && document.activeElement !== nm, "Esc in the name box leaves the box, not the Lot maker");
        const at = (x, y) => { const r = cv().getBoundingClientRect(); return {bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * L.pt, clientY: r.top + (y + 1) * L.pt}; };
        cv().dispatchEvent(new PointerEvent("pointerdown", at(12.5, 12.5))); cv().dispatchEvent(new PointerEvent("pointermove", at(15.5, 14.5))); cv().dispatchEvent(new PointerEvent("pointerup", at(15.5, 14.5)));
        await StudioLots.keep();
        const t = await until(() => toastOf(/Couldn't keep this lot/), "the keep's error (it was only in the console)");
        eq(t.querySelector("span").textContent, "Couldn't keep this lot: the disk is full. Your changes are only on this screen until it's kept. Try again.", "in the house style");
        const again = [...t.querySelectorAll("button")].find(b => b.textContent === "Keep it now");
        ok(again, "with Keep it now");
        q("#lmClose").click();
        await until(() => asked.length, "closing asks first");
        await sleep(60);
        ok(q("#studioLots") && asked.length === 1 && /couldn't be kept/.test(asked[0]), "closing asks first, and No keeps it open: " + asked.join(" | "));
        fail = false;
        again.click();
        await until(() => !toastOf(/Couldn't keep this lot/) && L.planId === "cccccccccccccccc", "kept with Keep it now, the error gone");
        q("#lmCheck").click();
        await until(() => q("#lmChecked"), "the check's answer");
        eq([q("#lmChecked").textContent, q("#lmChecked").title], ["Checked: 12 parts, 20 KB. It can go in the lot bin, but 1 room has no door yet. Add doors with Things.", "It would go in as cx_00012.package"], "the check in words, its file name only in the tooltip");
        q("#lmPut").click();
        const pt = await until(() => toastOf(/is in the lot bin/), "put in the lot bin");
        eq(pt.querySelector("span").textContent, "“My lot” is in the lot bin", "the lot named, not its file");
        // (audit of 8.47, item 51) what to do in the game stays on the first screen until it's closed
        const nx = await until(() => q("#lmNext"), "what to do next in the game");
        ok(/pick “My lot” and place it/.test(nx.textContent), "the steps: " + nx.textContent);
        q("#lmNextDone").click();
        ok(!q("#lmNext") && q("#studioLots [data-lm-start]"), "Done takes the steps away");
        q("#lmClose").click();
        await until(() => !q("#studioLots"), "closed without asking once kept");
        eq(asked.length, 2, "nothing more asked than Put's question");
        q("#lotMakerBtn").click();
        await until(() => q('#studioLots [data-lm-forget="dddddddddddddddd"]'), "Lots you're making");
        q('#studioLots [data-lm-forget="dddddddddddddddd"]').click();
        const d = await until(() => toastOf(/Deleted “Rose Cottage” from Lots you're making/), "the lot named in the delete's message");
        eq(d.dataset.keep, "1", "kept until closed, so its Undo doesn't go in 4 s");
        d.querySelector(".toast-x").click();
      } finally { window.fetch = realFetch; window.ask = realAsk; }
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× to close it");
    });

    await check("Studio: (Phase 6 stage 4) doors, windows and things from the game's own lots", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: true, roomsTested: true});
      const offer = {things: [{key: "Base/00000001/20", kind: "door", name: "Door value"}, {key: "Base/00000001/30", kind: "window", name: "Window double hung"},
                              {key: "Base/00000001/40", kind: "thing", name: "Fridge cheap"},
                              {key: "Base/00000001/50", kind: "thing", name: "Sofa value", parts: [[0, 0], [1, 0], [2, 0]], dir: 2}], tested: false};
      const realFetch = window.fetch, asked = [];
      window.fetch = (u, o, ...a) => {
        if (String(u).startsWith("/api/studio/lots/things.json")) { asked.push(String(u)); return Promise.resolve(new Response(JSON.stringify(offer), {headers: {"Content-Type": "application/json"}})); }
        return realFetch(u, o, ...a);
      };
      try {
        q('#studioLots [data-lm-start="empty"]').click();
        await until(() => q("#lmPlan") && StudioLots.state.pt, "the plan");
        q('#studioLots [data-lm-size="30x30"]').click();
        const L = StudioLots.state, cv = () => q("#lmPlan");
        const at = (x, y) => { const r = cv().getBoundingClientRect(); return {bubbles: true, button: 0, pointerId: 1, clientX: r.left + (x + 1) * L.pt, clientY: r.top + (y + 1) * L.pt}; };
        const drag = (a, b) => { cv().dispatchEvent(new PointerEvent("pointerdown", at(...a))); cv().dispatchEvent(new PointerEvent("pointermove", at(...b))); cv().dispatchEvent(new PointerEvent("pointerup", at(...b))); };
        const click = (x, y) => cv().dispatchEvent(new PointerEvent("pointerdown", at(x, y)));
        const pick = key => { const s = q("#lmThing"); s.value = key; s.dispatchEvent(new Event("change", {bubbles: true})); };
        drag([12.5, 12.5], [15.5, 14.5]);   // (a 4 by 3 room on tiles 12-15, 12-14)
        eq(q("#lmWalk").textContent, "1 room has no door yet. Add doors with Things.", "no door yet");
        q('#studioLots [data-lm-tool="things"]').click();
        await until(() => q("#lmThing"), "the things the game's own lots offer");
        ok(asked[0].includes("kind=home&width=30&depth=30"), "asked for this kind and size of lot: " + asked[0]);
        eq([...q("#lmThing").querySelectorAll("optgroup")].map(g => g.label), ["Doors", "Windows", "Everything else"], "one list a kind");
        pick("Base/00000001/20");
        ok(q("#lmThingTurn").disabled, "doors and windows turn to their wall, not with Turn");
        click(13.5, 13.5);
        ok(/go on a wall/.test(q("#lmPlanNote").textContent) && !L.things.length, "a door in the room's middle says why not");
        click(13.5, 12.2);   // (inside the room's top row, near its top wall)
        eq(L.things, [{key: "Base/00000001/20", kind: "door", x: 13, y: 12, dir: 0, level: 0}], "a door on the nearest wall, facing into the room");
        eq(q("#lmWalk").textContent, "Sims can reach everything", "the walk check counts the door");
        click(13.5, 12.2);
        ok(/already/.test(q("#lmPlanNote").textContent) && L.things.length === 1, "one on a tile");
        click(12.2, 13.5);   // (the left wall: a door's second part outside, at 11)
        eq(L.things[1], {key: "Base/00000001/20", kind: "door", x: 12, y: 13, dir: 6, level: 0}, "a door on the left wall faces right");
        click(11.5, 13.5);
        ok(/already/.test(q("#lmPlanNote").textContent) && L.things.length === 2, "its outside tile is taken");
        pick("Base/00000001/30"); click(15.8, 13.5);
        eq(L.things[2], {key: "Base/00000001/30", kind: "window", x: 15, y: 13, dir: 2, level: 0}, "a window on the right wall");
        pick("Base/00000001/40"); ok(!q("#lmThingTurn").disabled, "things turn");
        q("#lmThingTurn").click(); key("r", cv());
        click(14.5, 13.5);
        eq(L.things[3], {key: "Base/00000001/40", kind: "thing", x: 14, y: 13, dir: 4, level: 0}, "a fridge turned twice, a half turn");
        eq(q("#lmThings").textContent, "2 doors, 1 window, 1 thing", "Things placed");
        // (sent as the lot's own tiles: x = 29 - y, y = 29 - x, as walls and floors are)
        eq(StudioLots.planOut().things, [["Base/00000001/20", 17, 16, 0, 0], ["Base/00000001/20", 16, 17, 6, 0], ["Base/00000001/30", 16, 14, 2, 0], ["Base/00000001/40", 16, 15, 4, 0]], "the things sent to the tracker");
        const out = StudioLots.planOut();
        StudioLots.fromLot(out);
        eq(StudioLots.planOut(), out, "fromLot is planOut the other way, things and all");
        eq([StudioLots.wallKey(L.things[0]), StudioLots.wallKey(L.things[1]), StudioLots.wallKey(L.things[2])], ["13,12,h", "12,13,v", "16,13,v"], "each on its wall");
        q("#lmUndoStep").click(); eq(L.things.length, 3, "Undo takes the fridge away");
        q("#lmRedoStep").click(); eq(L.things.length, 4, "Redo puts it back");
        q('#studioLots [data-lm-tool="erase"]').click(); drag([11.5, 13.5], [11.5, 13.5]);
        eq(L.things.length, 3, "Erase on a door's outside tile takes the door");
        ok(q("#lmPut").disabled && /doors, windows and things go in once/.test(q("#studioLots").textContent), "Put waits for the things' sitting, though rooms are tested");
        q('#studioLots [data-lm-tool="things"]').click();
        q("#lmClear").click();
        eq([L.things.length, q("#lmThings").textContent], [0, "None"], "Clear takes them too");
        // (r36: a thing of several parts takes every part's tile, turned with it: a three-seat sofa)
        pick("Base/00000001/50"); L.thingDir = 2; click(13.5, 13.5);
        const sofa = L.things[0];
        eq([sofa.key, sofa.dir], ["Base/00000001/50", 2], "the sofa, facing as it did in its lot");
        eq(StudioLots.thingTiles(sofa), [[13, 13], [13, 12], [13, 11]], "its three tiles, along the lot's x (up the plan)");
        const turned = {...sofa, dir: 4};
        eq(StudioLots.thingTiles(turned), [[13, 13], [14, 13], [15, 13]], "a quarter turn turns its seats with it, as the tracker turns them (lotthings.turn_offset)");
        pick("Base/00000001/40"); click(13.5, 12.5);
        ok(/already/.test(q("#lmPlanNote").textContent) && L.things.length === 1, "a seat's tile is taken");
        q("#lmClear").click();
        // (audit 20 Dec) upstairs, a thing stands on a floor: none over the room below until one is laid there
        q('#studioLots [data-lm-tool="room"]').click(); drag([12.5, 12.5], [15.5, 14.5]);   // (Clear took the room too)
        q('#studioLots [data-lm-level="1"]').click(); q('#studioLots [data-lm-tool="things"]').click();
        await until(() => q("#lmThing"), "the things list upstairs");
        pick("Base/00000001/40"); click(13.5, 13.5);
        ok(L.level === 1 && /Upstairs, things go on a floor/.test(q("#lmPlanNote").textContent) && !L.things.length, "no thing upstairs in mid-air: " + q("#lmPlanNote").textContent);
        q('#studioLots [data-lm-level="0"]').click();
        eq(asked.length, 1, "the list read once for this kind and size");
      } finally { window.fetch = realFetch; }
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× to close it");
    });
    await check("Studio: (Phase 6 stage 7) a lot from a real building", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint", cost: 5}],
                                       floors: [{guid: "8d5b8978", name: "Carpet", cost: 3}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [], tested: false});
      const sq = (x, y, w, d) => [[x, y], [x, y + d], [x + w, y + d], [x + w, y]];
      const area = {credit: "Map data © OpenStreetMap contributors, ODbL", centre: [52.2, 0.13], left_out: 0, buildings: [
        {id: "way/2", name: "", kind: "garage", levels: null, height: null, roof: "", outline: sq(14, 2, 4, 3), holes: [], across: [4, 3]},
        {id: "way/1", name: "Rose Cottage", kind: "house", levels: 2, height: null, roof: "hipped", outline: sq(-4, -3, 8, 6), holes: [], across: [8, 6]}]};
      // (an L: 6 by 3 along the front and a 3 by 2 wing at the back left, at tiles 12-17, 13-17 of a 30 by 30 lot, 2
      // tiles back from the clear area's front)
      const tiles = [];
      for (let x = 12; x < 18; x++) for (let y = 15; y < 18; y++) tiles.push([x, y]);
      for (let x = 12; x < 15; x++) for (let y = 13; y < 15; y++) tiles.push([x, y]);
      const made = {template: [30, 30], at: [12, 13], tiles, storeys: 2, roof: "hipped", roofs: [[12, 15, 17, 17], [12, 13, 14, 14]], across: [6, 5],
                    lined_up: -12.4, turn: 0, match: 0.94, levels: 2};
      const realFetch = window.fetch, asked = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u) === "/api/studio/lots/area") { asked.push(["area", JSON.parse(o.body)]); return reply(area); }
        if (String(u) === "/api/studio/lots/building") { const b = JSON.parse(o.body); asked.push(["building", b]); return reply(b.turn === 1 ? {...made, turn: 1, sloping: 3, lined_up: 0.3} : made); }
        if (String(u).startsWith("/api/studio/lots/keep")) return reply({id: "p1"});
        if (String(u).startsWith("/api/studio/lots/things.json")) return reply({tested: false, things: [{key: "Base/1/20", kind: "door", name: "Door value"}, {key: "Base/1/30", kind: "window", name: "Window double hung"}, {key: "Base/1/31", kind: "window", name: "Window arched"}]});
        return realFetch(u, o, ...a);
      };
      try {
        q('#studioLots [data-lm-start="building"]').click();
        await until(() => q("#lmBldPlace"), "Find the building");
        ok(document.activeElement === q("#lmBldPlace"), "the place box has the focus");
        ok(/sends the address or position to OpenStreetMap's search and map service/.test(q("#lmBld").textContent), "it says what's sent, and where");
        q("#lmBldFind").click();
        ok(/Type the building's position/.test(q("#lmBld").textContent) && !asked.length, "nothing asked without a place");
        const place = q("#lmBldPlace"); place.value = "https://www.openstreetmap.org/#map=19/52.2/0.13";
        place.dispatchEvent(new Event("input", {bubbles: true}));
        place.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true}));
        await until(() => qa("#studioLots [data-lm-bld]").length === 2, "the buildings found");
        eq(asked[0], ["area", {place: "https://www.openstreetmap.org/#map=19/52.2/0.13"}], "the place sent as typed");
        eq(qa("#studioLots [data-lm-bld]").map(b => b.textContent), ["Garage, 4 × 3 m", "Rose Cottage, 2 storeys, 8 × 6 m"], "each named, nearest first");
        eq(StudioLots.building.pick, "way/1", "the building at the place given is picked");
        ok(/© OpenStreetMap contributors, ODbL/.test(q("#lmBld").textContent), "the map's credit shown");
        const map = q("#lmBldMap"), r = map.getBoundingClientRect(), m = StudioLots.building.mapAt;   // (a click on the garage on the map)
        const px = 8 + (16 - m.x0) * m.k, py = m.h - 8 - (3.5 - m.y0) * m.k;
        map.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, button: 0, pointerId: 1, clientX: r.left + px * r.width / map.width, clientY: r.top + py * r.height / map.height}));
        eq(StudioLots.building.pick, "way/2", "a click on the map picks the building there");
        q('#studioLots [data-lm-bld="way/1"]').click();
        q("#lmBldBuild").click();
        await until(() => StudioLots.state.w === 30 && StudioLots.building.made, "built");
        eq(asked[1][1].building.roof, "hipped", "its roof shape sent");
        ok(asked[1][1].turn === null && asked[1][1].kind === "home" && asked[1][1].building.outline.length === 4, "the best turn, the lot's kind and the outline");
        const L = StudioLots.state;
        eq([L.up[0].tiles.size, L.up[1].tiles.size], [24, 24], "floors on both storeys");
        eq(L.up[0].segs.size, 22, "walls all round the L, and none inside it");
        eq(L.up[0].segs.get("12,13,h"), ["2cd905d3", "2cd905d3"], "the chosen wall");
        ok(!L.up[0].segs.has("12,15,h") && L.up[0].segs.has("15,15,h"), "open where the wing joins, a wall beside it");
        eq(L.roofs, [[12, 15, 17, 17, "hipped", 1], [12, 13, 14, 14, "hipped", 1]], "roofs on top of the top storey");
        eq([L.name, L.desc], ["Rose Cottage", "Outline from OpenStreetMap: (c) OpenStreetMap contributors, ODbL."], "its name, and the credit in the description");
        eq(q("#lmBuilt").textContent.split(", ").slice(0, 3).join(", "), "2 storeys, 2 rooms, 44 walls", "a room a storey");
        ok(/^Rose Cottage, 2 storeys, 8 × 6 m: 6 × 5 m on the grid, two storeys, a hipped roof\. Its walls are turned 12°/.test(q("#lmBldSay").textContent), q("#lmBldSay").textContent);
        // (part 2: windows and doors from a photo of the front: a straight-on mapping takes the middle of the quad's
        // diagonals to the middle of the wall, as perspective does)
        const quad = [[70, 50], [330, 60], [350, 250], [50, 260]], mapQ = StudioLots.squareToQuad(quad), [cx, cy] = mapQ(0.5, 0.5);
        const cross = (([[x1, y1], [x2, y2]], [[x3, y3], [x4, y4]]) => { const d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4), t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / d; return [x1 + t * (x2 - x1), y1 + t * (y2 - y1)]; })([quad[0], quad[2]], [quad[1], quad[3]]);
        ok(Math.hypot(cx - cross[0], cy - cross[1]) < 1e-6 && Math.hypot(...mapQ(1, 1).map((v, i) => v - quad[2][i])) < 1e-6, "the mapping's middle and corner");
        q("#lmFacOpen").click();
        const pic = Object.assign(document.createElement("canvas"), {width: 400, height: 300}), pg = pic.getContext("2d");
        pg.fillStyle = "#304050"; pg.fillRect(0, 0, 400, 300);
        pg.fillStyle = "#d8c8a0"; pg.beginPath(); quad.forEach(([x, y], i) => i ? pg.lineTo(x, y) : pg.moveTo(x, y)); pg.fill();
        await StudioLots.facadeFrom(new File([await new Promise(r => pic.toBlob(r, "image/png"))], "front.png", {type: "image/png"}));
        await until(() => q("#lmFacPhoto"), "the photo, to click its corners");
        ok(/bottom left corner, at the ground/.test(q("#lmFacSay").textContent), "it asks for the bottom left first");
        const clickOn = (cv, u, v) => { const r = cv.getBoundingClientRect(); cv.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, button: 0, pointerId: 1, clientX: r.left + u * r.width, clientY: r.top + v * r.height})); };
        for (const [x, y] of [quad[3], quad[2], quad[1], quad[0]]) clickOn(q("#lmFacPhoto"), x / 400, y / 300);
        await until(() => q("#lmFacFlat"), "the front made flat");
        const fl = q("#lmFacFlat");
        eq([fl.width, fl.height], [240, 240], "6 m along by two 3 m storeys, at 40 pixels a metre");
        const inside = [...fl.getContext("2d").getImageData(5, 5, 1, 1).data].slice(0, 3), mid = [...fl.getContext("2d").getImageData(100, 100, 1, 1).data].slice(0, 3);
        ok(inside.every((v, i) => Math.abs(v - [0xd8, 0xc8, 0xa0][i]) < 30) && mid.every((v, i) => Math.abs(v - [0xd8, 0xc8, 0xa0][i]) < 30), "only the wall's own colour: corners to corners " + inside + " " + mid);
        const box = (cv, a, b) => { const r = cv.getBoundingClientRect(), at = ([u, v]) => ({bubbles: true, button: 0, pointerId: 1, clientX: r.left + u * r.width, clientY: r.top + v * r.height});
          cv.dispatchEvent(new PointerEvent("pointerdown", at(a))); cv.dispatchEvent(new PointerEvent("pointermove", at(b))); cv.dispatchEvent(new PointerEvent("pointerup", at(b))); };
        box(q("#lmFacFlat"), [0.05, 0.6], [0.3, 0.8]);                    // (a 1.5 m window on the ground floor: two of the game's)
        box(q("#lmFacFlat"), [0.7, 0.1], [0.9, 0.3]);                     // (one upstairs)
        box(q("#lmFacFlat"), [0.5, 0.5], [0.501, 0.501]);                 // (a click: nothing)
        q('#studioLots [data-lm-fac="door"]').click();
        box(q("#lmFacFlat"), [0.55, 0.55], [0.7, 0.95]);                  // (the front door)
        box(q("#lmFacFlat"), [0.3, 0.1], [0.45, 0.3]);                    // (a door upstairs: left off)
        eq(StudioLots.facade.boxes.map(b => b[4]), ["window", "window", "door", "door"], "four marked, the click not");
        ok(/2 windows and 2 doors marked/.test(q("#lmFacSay").textContent), q("#lmFacSay").textContent);
        eq([...q("#lmFacWindow").options].map(o => o.textContent), ["Window double hung", "Window arched"], "the game's own windows to choose from");
        const ws = q("#lmFacWindow"); ws.value = "Base/1/31"; ws.dispatchEvent(new Event("change", {bubbles: true}));
        q("#lmFacPut").click();
        eq([...new Set(L.things.filter(t => t.kind === "window").map(t => t.key))], ["Base/1/31"], "the window chosen");
        const placed = L.things.map(t => [t.kind, t.x, t.y, t.dir, t.level].join(" ")).sort();
        eq(placed, ["door 15 17 4 0", "window 12 17 4 0", "window 13 17 4 0", "window 16 17 4 1"], "on the front walls, facing the street, each on its storey");
        ok(/^4 windows and doors put on the front; 1 left off/.test(q("#lmFacSay").textContent), q("#lmFacSay").textContent);
        q("#lmFacPut").click();
        eq(L.things.length, 4, "the same again: nothing twice");
        q("#lmUndoStep").click(); q("#lmUndoStep").click();
        eq(L.things.length, 0, "Undo takes them off");
        q("#lmBldTurn").click();
        await until(() => asked.length === 3 && !StudioLots.building.busy, "turned");
        ok(q("#lmFacPhoto") && !StudioLots.facade.corners.length, "a new front: its corners clicked again, the photo kept");
        eq([asked[2][1].turn, StudioLots.building.turn], [1, 1], "a quarter turn asked for");
        const slope = q("#lmBldSay").textContent;
        ok(/ 3 tiles are on sloping ground, which is levelled under the house\./.test(slope), "sloping ground said");
        eq(/Lots like that go in the lot bin once levelling has been tested/.test(slope), !L.levelTested, "(8.35) the wait for levelling's game test said only while it's switched off");
        ok(!/Its walls are turned/.test(slope), "(8.35) no \"turned 0°\" when it already lines up: " + slope);
        q("#lmBldAgain").click();
        ok(q("#lmBldPlace") && q('#studioLots [data-lm-bld="way/1"]'), "back to the buildings");
      } finally { window.fetch = realFetch; }
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× to close it");
    });
    await check("Studio: (Phase 6 stage 7) walls and floors like a photo's, and a frame from a video", async () => {
      q("#lotMakerBtn").click();
      await until(() => q("#studioLots") && StudioLots.state.loaded, "the Lot maker");
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "aaaa0001", name: "Red paint", cost: 5}, {guid: "aaaa0002", name: "Brick", cost: 5}],
                                       floors: [{guid: "bbbb0001", name: "Oak", cost: 3}], wall: "aaaa0002", floor: "bbbb0001", roofCovers: [], tested: false});
      const realFetch = window.fetch, asked = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u) === "/api/studio/lots/colours") {
          const b = JSON.parse(o.body); asked.push(b);
          return reply({matches: [b.kind === "wall" ? [{guid: "cccc0009", name: "Not in this list", colour: "#c03030"}, {guid: "aaaa0001", name: "Red paint", colour: "#c83228"}, {guid: "aaaa0002", name: "Brick", colour: "#a04030"}]
                                                    : [{guid: "bbbb0001", name: "Oak", colour: "#806040"}]]});
        }
        return realFetch(u, o, ...a);
      };
      try {
        q('#studioLots [data-lm-start="photos"]').click();
        await until(() => q("#lmPlan") && StudioLots.state.pt, "the plan");
        ok(document.activeElement === q("#lmRoomOpen") && q("#lmRoomOpen").getClientRects().length && /Click a wall or floor in it/.test(q("#lmRoomPick").textContent), "From your photos: an empty lot, Open a photo or video to hand");
        const pic = Object.assign(document.createElement("canvas"), {width: 200, height: 100}), pg = pic.getContext("2d");
        pg.fillStyle = "#c83228"; pg.fillRect(0, 0, 100, 100); pg.fillStyle = "#806040"; pg.fillRect(100, 0, 100, 100);
        await StudioLots.roomFrom(new File([await new Promise(r => pic.toBlob(r, "image/png"))], "room.png", {type: "image/png"}));
        await until(() => q("#lmRoomPhoto"), "the photo");
        const click = (u, v) => { const cv = q("#lmRoomPhoto"), r = cv.getBoundingClientRect(); cv.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, button: 0, pointerId: 1, clientX: r.left + u * r.width, clientY: r.top + v * r.height})); };
        click(0.25, 0.5);
        await until(() => qa("#studioLots [data-lm-match]").length, "the nearest walls");
        eq(asked[0], {hood: StudioLots.state.hood, kind: "wall", colours: [[0xc8, 0x32, 0x28]]}, "the colour clicked, as a wall");
        eq(qa("#studioLots [data-lm-match]").map(b => b.textContent), ["Red paint", "Brick"], "only walls this lot's list has, nearest first");
        q('#studioLots [data-lm-match="aaaa0001"]').click();
        eq([StudioLots.state.wall, q("#lmWall").value], ["aaaa0001", "aaaa0001"], "chosen: the wall to build and paint with");
        q('#studioLots [data-lm-room="floor"]').click();
        click(0.75, 0.5);
        await until(() => asked.length === 2 && q('#studioLots [data-lm-match="bbbb0001"]'), "the nearest floors");
        eq([asked[1].kind, asked[1].colours], ["floor", [[0x80, 0x60, 0x40]]], "as a floor");
        // (a video: the moment picked over the Lot maker, that frame used as the photo)
        const vc = Object.assign(document.createElement("canvas"), {width: 64, height: 48}), vg = vc.getContext("2d");
        const rec = new MediaRecorder(vc.captureStream(10), {mimeType: "video/webm"}), parts = [];
        rec.ondataavailable = e => parts.push(e.data);
        rec.start();
        for (let i = 0; i < 8; i++) { vg.fillStyle = "#20a040"; vg.fillRect(0, 0, 64, 48); await new Promise(r => setTimeout(r, 100)); }
        await new Promise(r => { rec.onstop = r; rec.stop(); });
        const still = StudioLots.stillFrom(new File(parts, "room.webm", {type: "video/webm"}));
        await until(() => q("#lmFrameUse") && !q("#lmFrameUse").disabled, "the moment to pick");
        ok(q(".lm-frame[role=dialog]") && document.activeElement === q("#lmFrameCancel"), "over the Lot maker, Cancel to hand");
        q("#lmFrameUse").click();
        const cv = await still;
        ok(cv && cv.width === 64 && !q(".lm-frame"), "the frame, and the picker gone");
        const px = cv.getContext("2d").getImageData(32, 24, 1, 1).data;
        ok(Math.abs(px[0] - 0x20) < 40 && Math.abs(px[1] - 0xa0) < 40 && Math.abs(px[2] - 0x40) < 40, "that frame's picture: " + [...px]);
        const again = StudioLots.stillFrom(new File(parts, "room.webm", {type: "video/webm"}));
        await until(() => q("#lmFrameCancel"), "the picker again");
        key("Escape", q("#lmFrameCancel"));
        eq(await again, false, "Escape: nothing used (8.35: false, the player's own Cancel, so no error)");
        ok(q("#studioLots"), "and the Lot maker still open");
        q("#lmRoomClose").click();
        ok(q("#lmRoomOpen"), "the photo closed");
        {   // (8.35) a file that isn't a photo: said in its own box, in the house style, not in the plan's note
          const inp = q("#lmRoomFile"), dt = new DataTransfer();
          dt.items.add(new File(["not a picture"], "notes.txt", {type: "text/plain"}));
          inp.files = dt.files; inp.dispatchEvent(new Event("change", {bubbles: true}));
          await until(() => /Couldn't open that photo/.test(q("#lmRoomPick").textContent), "the photo's error");
          ok(q("#lmRoomPick .sc-err") && /^Couldn't open that photo: it isn't a photo or video this page can show, or it's over 40 MB\. Try a JPEG or MP4\.$/.test(q("#lmRoomPick .sc-err").textContent), q("#lmRoomPick").textContent);
          ok(!/photo/.test(q("#lmPlanNote").textContent), "not in the plan's note: " + q("#lmPlanNote").textContent);
        }
        // (a phone's room scan: a closed 4 by 3 room at tiles 13-16, 14-16, its door at the back, a wide window on the right)
        const walls = [];
        for (let x = 13; x < 17; x++) walls.push([x, 14, "h"], [x, 17, "h"]);
        for (let y = 14; y < 17; y++) walls.push([13, y, "v"], [17, y, "v"]);
        const scan = {template: [30, 30], at: [13, 14], across: [4, 3], walls, doors: [[14, 14, "h", 1]], windows: [[17, 15, "v", 2]],
                      objects: [[15, 16, "fridge"], [14, 15, "stairs"]], storeys: 2, lined_up: 3.2};
        const sent = [];
        window.fetch = (u, o, ...a) => {
          if (String(u) === "/api/studio/lots/scan") { sent.push(JSON.parse(o.body)); return reply(scan); }
          if (String(u).startsWith("/api/studio/lots/things.json")) return reply({tested: false, things: [{key: "Base/1/20", kind: "door", name: "Door value"}, {key: "Base/1/30", kind: "window", name: "Window double hung"}, {key: "Base/1/40", kind: "thing", name: "Fridge cheap"}]});
          return realFetch(u, o, ...a);
        };
        await StudioLots.scanFrom(new File([JSON.stringify({walls: []})], "room.json", {type: "application/json"}));
        const L = StudioLots.state;
        ok(sent[0] && sent[0].kind === "home" && sent[0].size[0] === 30 && typeof sent[0].file === "string", "sent with the lot's size");
        eq([L.up[0].segs.size, L.up[0].tiles.size], [14, 12], "its walls, and floors in the room they close");
        eq(L.things.map(t => [t.kind, t.x, t.y, t.dir].join(" ")).sort(), ["door 14 14 0", "thing 15 16 0", "window 16 15 2", "window 16 16 2"], "door and windows on their walls facing in; the fridge");
        ok(/^From the scan, 4 × 3 m: 14 walls, 1 door, 2 windows and 1 thing; 1 left off \(not in your game's lists, or no room for it\)\. It has more storeys: the ground floor's taken\. Undo takes it off\.$/.test(q("#lmScanSay").textContent), q("#lmScanSay").textContent);
        q("#lmUndoStep").click();
        eq([L.up[0].segs.size, L.things.length], [0, 0], "Undo takes it all off");
        // (8.47) a storey above, its own walls, window and things over the ground floor's; a wall past the house is left off
        Object.assign(scan, {up: [{walls: [...walls, [19, 15, "h"]], doors: [], windows: [[17, 14, "v", 1]], objects: [[13, 14, "fridge"]]}]});
        await StudioLots.scanFrom(new File([JSON.stringify({walls: []})], "house.json", {type: "application/json"}));
        eq([L.up[1].segs.size, L.up[1].tiles.size, L.level], [14, 12, 0], "upstairs' walls and floors, the ground floor still shown");
        eq(L.things.filter(t => t.level === 1).map(t => [t.kind, t.x, t.y, t.dir].join(" ")).sort(), ["thing 13 14 0", "window 16 14 2"], "and its window and fridge");
        ok(/2 storeys, 28 walls.* Add stairs with Things/.test(q("#lmScanSay").textContent), q("#lmScanSay").textContent);
        q("#lmUndoStep").click();
        eq([L.up[1].segs.size, L.things.length], [0, 0], "one Undo for both storeys");
        delete scan.up;
        const nSent = sent.length;
        // several rooms of one home at once: put together as one scan's rooms, in the order picked
        ok(q("#lmScanFile").multiple, "several scans can be picked");
        await StudioLots.scanFrom([new File([JSON.stringify({walls: [1], version: 2})], "kitchen.json"), new File([JSON.stringify({rooms: [{walls: [2]}, {walls: [3]}]})], "upstairs.json")]);
        eq(atob(sent[nSent].file), JSON.stringify({rooms: [{walls: [1], version: 2}, {walls: [2]}, {walls: [3]}]}), "three rooms sent as one");
        q("#lmUndoStep").click();
        sent.length = 0;
        await StudioLots.scanFrom([new File(["{"], "broken.json"), new File(["{}"], "room.json")]);
        eq([sent.length, q("#lmScanSay").textContent], [0, "Couldn't use the room scan: broken.json isn't a room scan saved as JSON. Choose another file."], "a broken one named, nothing sent");
        ok(q("#lmScanSay").classList.contains("sc-err") && q("#lmScanSay").getAttribute("role") === "alert", "(8.35) shown as an error, not a hint");
        // (Phase 6 extra) a lot from a friend's game: what this game hasn't got swapped or left off, and said
        const friends = {kind: "home", width: 30, depth: 30, name: "From Sam", description: "",
                         plan: {walls: [[10, 10, 10, 11, "aaaa0001", "ffff0001"]], floors: [[10, 10, "ffff0002"], [11, 10, "bbbb0001"]], roofs: [], roof: "ffff0003",
                                things: [["Base/00000001/20", 10, 9, 0, 0], ["Pack9/00000004/7", 11, 9, 0, 0]]}};
        window.fetch = (u, o, ...a) => {
          if (String(u) === "/api/studio/lots/plan") return reply({lot: friends});
          if (String(u).startsWith("/api/studio/lots/things.json")) return reply({tested: false, things: [{key: "Base/00000001/20", kind: "door", name: "Door value"}]});
          if (String(u) === "/api/studio/lots/keep") return reply({id: "abcdefabcdef0123", saved: 1});
          return realFetch(u, o, ...a);
        };
        L.offerFor = "";   // (the things list read again: the stub above lists other keys)
        L.plans = [{id: "abcdefabcdef0123", name: "From Sam", kind: "home", width: 30, depth: 30, saved: 1, walls: 1}];
        q("#lmHome").click();
        await until(() => q('[data-lm-plan="abcdefabcdef0123"]'), "the friend's lot listed");
        q('[data-lm-plan="abcdefabcdef0123"]').click();
        await until(() => /Your game hasn't got everything/.test(q("#lmPlanNote")?.textContent || ""), "the line about what's missing");
        eq(q("#lmPlanNote").textContent, "Your game hasn't got everything this lot uses: 3 walls and floors now use your chosen ones, and 1 door, window or thing was left off. Undo shows it as it was.", "said plainly");
        eq([[...L.up[0].segs.values()][0], [...L.up[0].tiles.values()].sort(), L.things.map(t => t.key), L.roof], [["aaaa0001", L.wall], [L.floor, "bbbb0001"].sort(), ["Base/00000001/20"], L.roofDefault], "swapped and left off");
        ok(L.roofDefault, "a roof this game hasn't got becomes the default covering, never none");
        // (Phase 6 extra) Lot check, on the start screen
        window.fetch = (u, o, ...a) => String(u).startsWith("/api/studio/lots/health.json") ? reply({middle: 200, lots: [
          {id: 1, name: "10 Oak Street", things: 150, missing: [["Sofa retro", 2], ["Lamp", 1]], missing_kinds: 2, busy: false, crashes: 0, near_limit: 0},
          {id: 2, name: "Big House", things: 820, missing: [], missing_kinds: 0, busy: true, crashes: 2, near_limit: 2},
          {id: 3, name: "Quiet Lot", things: 90, missing: [], missing_kinds: 0, busy: false, crashes: 0, near_limit: 0, reach: {judged: true, shut: []}},
          {id: 4, name: "Pool House", things: 90, missing: [], missing_kinds: 0, busy: false, crashes: 0, near_limit: 0, reach: {judged: false, why: "it has a pool or a lift the check doesn't follow yet"}},
          {id: 5, name: "Shut Kitchen", things: 90, missing: [], missing_kinds: 0, busy: false, crashes: 0, near_limit: 0,
           reach: {judged: true, shut: [["on the ground floor", ["Fridge cheap"], 1], ["on the first floor", ["Bed", "Desk", "Chair", "Lamp"], 5]]}}]}) : realFetch(u, o, ...a);
        q("#lmHome").click();
        q("#lmHealthGo").click();
        await until(() => q("#lmHealth .lm-health"), "the lots checked");
        eq(qa("#lmHealth li").map(li => li.textContent), ["10 Oak Street: needs 2 things that aren't in your game or Downloads: Sofa retro (2), Lamp.",
          "Big House: busy: 820 things, against 200 on the neighbourhood's middle lot; the game crashed here 2 times, each near its memory limit.",
          "Shut Kitchen: Sims may not be able to reach Fridge cheap on the ground floor, or Bed, Desk, Chair and 2 more on the first floor."], "only the lots with something to say");
        ok(/1 lot wasn't checked for them: lifts and some stairs/.test(q("#lmHealth").textContent), "says a lot wasn't judged");
        // (Phase 6 extra) Lot history: every lot to pick from, its versions with what changed
        eq(qa("#lmHistLot option").map(o => o.textContent), ["10 Oak Street", "Big House", "Quiet Lot", "Pool House", "Shut Kitchen"], "every lot checked can show its history");
        const histAsked = [];
        window.fetch = (u, o, ...a) => {
          const url = String(u);
          if (url.startsWith("/api/studio/lots/history.json")) { histAsked.push(url); return reply({versions: [
            {from: "now", at: 1797400000, things: 5, added: [["Sofa value", 2]], removed: [["Chair dining value", 1]]},
            {from: "N001 2026-12-12 10.00.zip", at: 1797300000, things: 4, added: [], removed: []},
            {from: "N001 2026-12-10 10.00.zip", at: 1797200000, things: 4, added: [], removed: []}]}); }
          if (url.startsWith("/api/studio/lot.json")) {
            histAsked.push(url);
            return reply(/from=N001%202026-12-10/.test(url) ? {error: "Couldn't draw that lot as it was: that backup isn't there any more."}
              : {body: {parts: []}, room: true, noshadow: true, noframe: true, label: "Lot", slots: [], use: "", lot: {w: 30, d: 30, spot: [20, 15], level: 1, floors: [[1, 0]]}});
          }
          return realFetch(u, o, ...a);
        };
        q("#lmHistLot").value = "2";
        q("#lmHistGo").click();
        await until(() => qa("#lmHist [data-lm-ver]").length === 3, "the lot's versions");
        ok(/lots\/history\.json\?hood=.*&id=2$/.test(histAsked[0]), "asked for Big House's history: " + histAsked[0]);
        ok(/^Now 5 things; added: Sofa value \(2\); taken away: Chair dining value$/.test(qa("#lmHist .lm-hist li")[0].textContent), qa("#lmHist .lm-hist li")[0].textContent);
        ok(/4 things; no things changed$/.test(qa("#lmHist .lm-hist li")[1].textContent) && /4 things$/.test(qa("#lmHist .lm-hist li")[2].textContent), "unchanged said, except for the oldest");
        const histCv = () => q("#lmHistHost canvas");
        await until(() => histCv() && /from=now/.test(histAsked.at(-1)) && !/Drawing|Reading/.test(q("#lmHistMsg").textContent), "now drawn");
        const firstCv = histCv();
        q('#lmHist [data-lm-ver="1"]').click();
        await until(() => /from=N001%202026-12-12/.test(histAsked.at(-1)) && histCv() !== firstCv && !/Drawing/.test(q("#lmHistMsg").textContent), "the 12 Dec backup drawn");
        ok(!histCv().getContext("webgl2")?.isContextLost(), "drawn on a canvas that can still draw (a closed view's canvas never gets its 3D back)");
        q('#lmHist [data-lm-ver="2"]').click();
        eq(q('#lmHist [data-lm-ver="2"]').getAttribute("aria-pressed"), "true", "the oldest chosen");
        await until(() => q("#lmHistMsg").textContent && !/Drawing/.test(q("#lmHistMsg").textContent), "its 3D view tried");
        ok(/Couldn't/.test(q("#lmHistMsg").textContent), "a reason when it can't be drawn: " + q("#lmHistMsg").textContent);
        q("#lmHistClose").click();
        ok(!q("#lmHist"), "the history closed");
      } finally { window.fetch = realFetch; }
      q("#lmClose").click();
      await until(() => !q("#studioLots"), "× to close it");
    });
    await check("Studio: (Phase 7) the Lot maker's tour of what's new", async () => {
      try {
        await whatsNew("7.98", "8.01", false);
        await until(() => q('#ask[open] [data-wn-feature="lotmaker"]'), "offered after an update past 8.00");
        eq(document.activeElement, q('#ask [data-wn-feature="lotmaker"]'), "the keyboard starts on it");
        q('#ask [data-wn-feature="lotmaker"]').click();
        await until(() => q("#tourCard h2")?.textContent === "The Lot maker", "the tour starts");
        ok(tourTarget(tour.steps[0]) === q("#lotMakerBtn"), "pointing at the Lot maker's button");
        const seen = [];
        for (let i = 1; i < tour.steps.length; i++) {
          q("#tourNext").click();
          await until(() => tour?.i === i && q("#tourCard h2")?.textContent === tour.steps[i].title, `step ${i + 1}`);
          await until(() => tourTarget(tour.steps[i]) || i === 0, `step ${i + 1} points at something`);
          seen.push([tour.steps[i].title, !!window.StudioLots?.state?.open]);
        }
        eq(seen.map(([t]) => t), ["Ways to start", "Lots you're making", "In your lot bin", "Check lots, and Lot history", "The guide", "From the Map"], "every step");
        eq(seen.map(([, o]) => o), [true, true, true, true, true, false], "the Lot maker open for its steps, closed for the Map's");
        q("#tourNext").click();
        await until(() => !q("#tourCard"), "Finish ends it");
        ok(!window.StudioLots?.state?.open, "nothing left open");
        StudioLots.open({});
        await until(() => StudioLots.state.loaded, "the Lot maker opened by the player");
        startTour("lotmaker");
        await until(() => q("#tourCard #tourEnd"), "the tour from Tours");
        q("#tourEnd").click();
        await until(() => !q("#tourCard"), "ended");
        ok(StudioLots.state.open, "a Lot maker the player had open stays open");
      } finally { endTour(false); if (q("#ask").open) q("#ask").close(); window.StudioLots?.close?.(); }
    });

    await check("Studio: (Phase 7) Lot check and Lot history for one lot, from the Map and from a crash", async () => {
      const realFetch = window.fetch, realLots = Studio.lots, asked = [], opened = [], box = document.createElement("div");
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      const lots = [{id: 1, name: "10 Oak Street", things: 150, missing: [["Lamp", 1]], missing_kinds: 1, busy: false, crashes: 0, near_limit: 0},
                    {id: 2, name: "Big House", things: 820, missing: [], missing_kinds: 0, busy: true, crashes: 2, near_limit: 2},
                    {id: 3, name: "Quiet Lot", things: 90, missing: [], missing_kinds: 0, busy: false, crashes: 0, near_limit: 0}];
      try {
        window.fetch = (u, o, ...a) => {
          const url = String(u);
          if (url.startsWith("/api/studio/lots/health.json") || url.startsWith("/api/studio/lots/history.json")) {
            asked.push(url);
            return reply(url.includes("health") ? {middle: 120, lots} : {versions: []});
          }
          return realFetch(u, o, ...a);
        };
        await StudioLots.open({lot: {name: " big house"}, check: true});
        await until(() => q("#lmHealth .lm-focus"), "the crash's lot marked");
        eq(q("#lmHealth .lm-focus b").textContent, "Big House", "found by its name, as a crash report gives it");
        eq(document.activeElement, q("#lmHealth .lm-focus"), "and focused");
        eq(q("#lmHistLot").value, "2", "its history ready to show");
        await StudioLots.open({lot: {id: 3, name: "Quiet Lot"}, check: true});
        await until(() => q("#lmHealth .lm-health"), "checked again");
        ok(/Nothing found on Quiet Lot\./.test(q("#lmHealth").textContent) && !q("#lmHealth .lm-focus"), "a lot with nothing to say is said to be clear");
        await StudioLots.open({lot: {id: 9, name: "Gone Lot"}, check: true});
        await until(() => q("#lmHealth .lm-health"), "checked a third time");
        ok(/Gone Lot isn't one of this neighbourhood's lots with a lot file/.test(q("#lmHealth").textContent), "a lot it hasn't got is said");
        await StudioLots.open({lot: {id: 1, name: "10 Oak Street"}, check: true, history: true});
        await until(() => q("#lmHist") && !/Reading/.test(q("#lmHist").textContent), "the lot's history");
        ok(/history\.json\?hood=.*&id=1$/.test(asked.at(-1)), "that lot's history asked for: " + asked.at(-1));
        StudioLots.close();
        await StudioLots.open({});
        await until(() => StudioLots.state.loaded, "opened plainly");
        ok(!q("#lmHealth .lm-health") && asked.length === 5, "opened from the side bar, nothing is checked until asked");
        StudioLots.close();
        // the ways there: a crash on a lot, and a lot on the Map
        Studio.lots = o => { opened.push(o); };
        const c = {file: "0b5fd9e1.dmp", t: Date.now() / 1000 - 3600, kind: "dump", where: null, complete: true, code: "0xC0000005", recent: false,
                   visit: {household: "Goth", lot: "Pleasant <Lane>", hood: null, home: current}};
        document.body.append(box);
        box.innerHTML = stabCrashHtml({last: c, crashes: [c]}, true);
        const b = box.querySelector("[data-stab-lot]");
        ok(b && b.dataset.lot === "Pleasant <Lane>" && b.textContent === "Check Pleasant <Lane> in Lot check" && b.dataset.stabLot === current, "the crash's lot, from the Live link");
        box.innerHTML = stabCrashHtml({last: {...c, visit: {...c.visit, lot: ""}}, crashes: []}, true);
        ok(!box.querySelector("[data-stab-lot]"), "no lot, no button");
        // (the map's lot panel, drawn from a made-up map: the test neighbourhood has no map file)
        Object.assign(MAP, {hood: current, area: "main", sel: 7, idx: 0, story: {7: {periods: [], names: [], events: [], since: 0}},
                            geo: {main: {lots: [{id: 7, name: "Oak Corner", type: 0, size: "3x3"}]}}, states: [{lots: {7: ["Oak Corner"]}, homes: {}}]});
        renderMapSide();
        ok(q("#mapSide [data-map-lotcheck]") && q("#mapSide [data-map-lothist]"), "Check this lot and Lot history on the lot's panel");
        q("#mapSide [data-map-lothist]").click();
        eq([opened.length, opened[0].hood, opened[0].lot, opened[0].check, opened[0].history], [1, current, {id: 7, name: "Oak Corner"}, true, true], "Lot history opens the Lot maker on that lot");
        q("#mapSide [data-map-lotcheck]").click();
        eq([opened[1].lot.id, opened[1].history], [7, false], "and Check this lot on its Lot check");
        MAP.area = "sub"; MAP.geo.sub = MAP.geo.main; renderMapSide();
        ok(!q("#mapSide [data-map-lotcheck]"), "only on the main area's lots");
      } finally {
        window.fetch = realFetch; Studio.lots = realLots; box.remove(); StudioLots.close();
        Object.assign(MAP, {hood: null, area: "main", sel: null, geo: {}, story: {}, states: [], idx: 0}); $("#mapSide").innerHTML = "";
      }
    });
    await check("Studio: (8.47) a video this window can't read, converted by Windows", async () => {
      await until(() => window.StudioConvert, "the converter's file");
      const realFetch = window.fetch, realAsk = window.ask, sent = [];
      let state = {state: "busy", pct: 40, why: ""};
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        const s = String(u);
        if (s === "/api/studio/convert") { const b = JSON.parse(o.body); sent.push(b.op); return reply(b.op === "start" ? {id: "ab", at: atob(b.data).length} : b.op === "add" ? {at: b.at + atob(b.data).length} : {ok: true}); }
        if (s === "/api/studio/convert?id=ab") return reply(state);
        if (s === "/api/studio/convert/file?id=ab") return Promise.resolve(new Response("new video"));
        return realFetch(u, o, ...a);
      };
      window.ask = async () => true;
      try {
        eq([StudioConvert.could({name: "a.MOV"}), StudioConvert.could({name: "a.txt"}), await StudioConvert.offer(new File(["x"], "a.txt"), "")], [true, false, null], "only videos");
        const going = StudioConvert.offer(new File([new Uint8Array(3e6)], "old.wmv"), "It can't be read.");
        await until(() => /Converting the video/.test(q(".studio-convert")?.textContent || ""), "how far it's got");
        state = {state: "done", pct: 100, why: ""};
        const f = await going;
        eq([f.name, await f.text(), sent.join(" ")], ["old.mp4", "new video", "start add go stop"], "sent in pieces, the new one taken, and cleared away");
        ok(!q(".studio-convert"), "its box gone");
        state = {state: "busy", pct: 10, why: ""}; sent.length = 0;
        const again = StudioConvert.offer(new File(["x"], "old.wmv"), "");
        (await until(() => /Converting/.test(q(".studio-convert")?.textContent || "") && q(".studio-convert button"), "a Stop button")).click();
        eq([await again, sent.at(-1)], [null, "stop"], "stopped");
        state = {state: "failed", pct: 0, why: "Windows has no reader for its kind of video"};
        eq(await StudioConvert.offer(new File(["x"], "old.wmv"), ""), null, "one Windows can't read");
        ok(/Couldn't convert the video: Windows has no reader/.test(document.body.textContent), "and why");
      } finally { window.fetch = realFetch; window.ask = realAsk; }
    });
    await check("Studio: (8.47) new shapes of clothes, hair, glasses and jewellery", async () => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const mesh = {v: b64(new Float32Array([0, 0, 0, 0.3, 0, 0, 0, 0, 1])), t: b64(new Uint32Array([0, 1, 2])), c: b64(new Uint8Array([200, 40, 40]))};
      const realFetch = window.fetch, asked = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        const s = String(u);
        if (s.includes("/api/studio/make/items.json") && s.includes("only=shapes")) return reply({items: s.includes("kind=clothes") ? [{key: "2c17b74a:00000001", label: "EZ Evac, Inc.'s Long dress, black", who: "women", what: "outfit"}] : [], total: 1});   // (1024: a comma of its own in the name)
        if (s.startsWith("/api/studio/shapes/")) {
          const b = JSON.parse(o.body); asked.push([s.split("/").pop(), b]);
          if (s.endsWith("/plan")) return reply({what: "clothes", part: "full outfit", colours: 1, points: 3, tested: false, with: [], mesh, sliders: [["fit", "Looser or tighter", -8, 40, "mm"], ["length", "Skirt length", -10, 40, "%"]]});
          if (s.endsWith("/move")) return reply(b.obj === "v 9 9 9" ? {error: "Couldn't show it: a point is too far."} : {v: b64(new Float32Array([0, 0, 0, 0.4, 0, 0, 0, 0, 1]))});
          if (s.endsWith("/check")) return reply({ok: true, problems: [], size: 30720, resources: 11, colours: 1});
        }
        return realFetch(u, o, ...a);
      };
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        if (q("#mkHome") && !q("#mkHome").hidden) { q("#mkHome").click(); await until(() => q("#studioMaker [data-mk-kind]"), "back to the start"); }
        q('#studioMaker [data-mk-kind="shapes"]').click();
        (await until(() => q("#studioMaker [data-sh-item]"), "the game's clothes")).click();
        await until(() => q("#shView"), "its shape");
        eq([...document.querySelectorAll("#studioMaker [data-sh]")].map(e => `${e.dataset.sh} ${e.min} ${e.max}`).join(", "), "fit -8 40, length -10 40", "the sliders this piece has");
        ok(q("#shPut").disabled && /passed a test in the game/.test(q(".mk-tb-form").textContent), "Put waits for the game test, and says so");
        ok(!StudioMaker.state.dirty, "nothing to lose yet");
        ok(q("#shName").value.includes("EZ Evac, Inc.'s Long dress") && !/black/.test(q("#shName").value), "(1024) named in full, without the colour: " + q("#shName").value);
        const fit = q('[data-sh="fit"]');
        fit.value = "20"; fit.dispatchEvent(new Event("input", {bubbles: true}));
        await until(() => StudioShapes.state.v?.[3] > 0.39, "the new points drawn");
        eq(JSON.stringify(asked.at(-1)[1].sliders), '{"fit":20}', "what was asked for");
        ok(StudioMaker.state.dirty, "a change to lose");
        q("#shCheck").click();
        await until(() => /Checked: 11 parts, 30 KB, in one colour/.test(q(".mk-tb-form").textContent), "the check's answer");
        await StudioShapes.openObj(new File(["# x\nv 1 2 3\nvt 0 0\nf 1 1 1\n"], "mine.obj"));
        await until(() => asked.at(-1)[1].obj === "v 1 2 3", "only the points of the file sent");
        ok(/Using the shape in “mine.obj”/.test(q(".mk-tb-form").textContent) && !q("[data-sh]"), "in place of the sliders");
        await StudioShapes.openObj(new File(["v 9 9 9"], "far.obj"));
        await until(() => /too far/.test(q(".mk-tb-form").textContent), "a file it can't use, said");
        ok(q("[data-sh]"), "and the sliders are back");
      } finally { window.fetch = realFetch; StudioMaker.state.dirty = false; }
    });
    await check("Studio: (Phase 6 stage 5) tables from their sizes in Make for the game", async () => {
      const info = {kinds: [{key: "endtable", label: "End table", height: 80}, {key: "lowtable", label: "Low side table", height: 50},
                            {key: "sofa", label: "Sofa", height: 100, tested: false, bases: {arms: "With arms", plain: "Without arms"}, finishes: ["Cushions", "Frame"],
                             fields: {width: ["Width", 235, 296, 260], depth: ["Depth", 70, 90, 80], top: ["Back height", 75, 110, 90], leg: ["Arm width", 8, 25, 14]}},
                            {key: "drawers", label: "Chest of drawers", height: 100, tested: false, opens: true, bases: {bars: "Long handles", knobs: "Knobs"}, finishes: ["Drawers", "Case"],
                             fields: {width: ["Width", 125, 198, 160], depth: ["Depth", 70, 90, 84], top: ["Height", 122, 150, 130], leg: ["Rows of drawers", 3, 6, 4]}},
                            {key: "singlebed", label: "Single bed", height: 93, bases: {plain: "Plain boards", slats: "Slatted boards"}, finishes: ["Boards", "Base and legs"], tested: false, deep: 3,
                             legs: {four: "Four legs", solid: "Solid base"}, bedding: {blue: "Blue", leopard: "Leopard print"},
                             fields: {width: ["Headboard height", 60, 180, 110], depth: ["Footboard height", 40, 110, 65], top: ["Board thickness", 3, 9, 5], leg: ["Leg and post width", 4, 10, 7]}}],
                    finishes: [["floor_ash", "Oakley Street"], ["floor_oakdark", "KwikGro"]], bases: ["four", "pedestal", "solid"],   // (1020: named as the catalogue does, which says nothing of what they're made of)
                    sizes: {width: [30, 98], depth: [30, 98], top: [2, 8], leg: [3, 12]}, price: [10, 5000], tested: false};
      const realFetch = window.fetch, asked = [], shapes = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u).startsWith("/api/studio/tables.json")) return reply(info);
        if (String(u) === "/api/studio/tables/shape") {
          const b = JSON.parse(o.body), w = b.width / 200, d = b.depth / 200, n = b.kind === "sofa" ? 3 : 1, c = (n - 1) / 2;
          if (b.kind === "singlebed") { shapes.push(b); return reply({tiles: 1, deep: 3, looks: {}, middle: [0, 0.84, w], boxes: [["top", -0.45, -0.33, 0.2, 0.45, -0.28, w * 2], ["frame", -0.44, -0.28, 0.2, 0.44, 2.01, 0.4], ["bedding", -0.44, -0.27, 0.4, 0.44, 2, 0.7]]}); }
          return reply({tiles: n, middle: [c, 0, 0.4], boxes: [["frame", c - 0.05, -0.05, 0, c + 0.05, 0.05, 0.76], ["top", c - w, -d, 0.76, c + w, d, 0.8]]});
        }
        if (String(u) === "/api/studio/tables/check") { asked.push(JSON.parse(o.body)); return reply({ok: true, problems: [], size: 30720, resources: 21, height: 80, cost: 1000, tested: false}); }
        return realFetch(u, o, ...a);
      };
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        if (q("#mkHome") && !q("#mkHome").hidden) { q("#mkHome").click(); await until(() => q("#studioMaker [data-mk-kind]"), "back to the start"); }
        const card = q('#studioMaker [data-mk-kind="tables"]');
        ok(card && !/Needs a game test/.test(card.textContent), "a card in Homes, ready since 8.23 (the 19 Dec night sitting)");
        card.click();
        await until(() => q("#mkTbFront"), "the tables form");
        eq(q('[data-tb="kind"]').selectedOptions[0].textContent, "End table (top at 80 cm)", "each kind with its top's height");
        eq(q('[data-tb="top_finish"]').value, "floor_oakdark", "a wood finish to start");
        ok(q("#mkTbPut").disabled, "Put waits for the game test");
        ok(/can't go in the game until/.test(q(".mk-tb-form").textContent), "and says so");
        ok(!StudioMaker.state.dirty, "nothing to lose yet");
        const w = q('[data-tb="width"]');
        w.value = "150"; w.dispatchEvent(new Event("change", {bubbles: true}));
        eq(w.value, "98", "a size past the tile is brought back to the most");
        const carryOn = async kind => {   // (8.44) All kinds keeps it as a draft, and Carry on opens it again
          q("#mkHome").click();
          const go = await until(() => q("#studioMaker [data-mk-draft]"), "the draft under Carry on");
          go.click();
          await until(() => StudioMaker.state.kind === kind && StudioMaker.state.draftId, "the draft opened");
        };
        await carryOn("tables");
        await until(() => q('[data-tb="width"]'), "the form again");
        eq([q('[data-tb="width"]').value, StudioMaker.state.dirty], ["98", false], "the size kept");
        const b = q('[data-tb="base"]');
        b.value = "pedestal"; b.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => /98 by 45 cm on one tile/.test(q("#mkTbSay").textContent), "the views' line follows the sizes");
        const px = q("#mkTbTop").getContext("2d").getImageData(q("#mkTbTop").width / 2, q("#mkTbTop").height / 2, 1, 1).data;
        ok(px[3] > 0, "the table is drawn from above");
        // (8.47) another kind has its own sizes, styles and words, and its own starting sizes
        const kind = v => { const s = q('[data-tb="kind"]'); s.value = v; s.dispatchEvent(new Event("change", {bubbles: true})); };
        kind("sofa");
        eq([...document.querySelectorAll(".mk-tb-form .sc-field > span")].map(s => s.textContent).slice(1, 8).join(", "),
           "Width (cm), Depth (cm), Back height (cm), Arm width (cm), Style, Cushions, Frame", "a sofa's own fields");
        eq([q('[data-tb="width"]').value, q('[data-tb="base"]').value].join(" "), "260 arms", "and where they start");
        await until(() => /260 by 80 cm on 3 tiles in a row/.test(q("#mkTbSay").textContent), "drawn on its three tiles");
        kind("endtable");
        eq([q('[data-tb="width"]').value, q('[data-tb="base"]').value].join(" "), "60 four", "back to a table's own");
        for (const [f, v] of [["width", "98"], ["base", "pedestal"]]) { const e = q(`[data-tb="${f}"]`); e.value = v; e.dispatchEvent(new Event("change", {bubbles: true})); }
        q("#mkTbCheck").click();
        await until(() => /Checked: 21 parts/.test(q(".mk-tb-form").textContent), "the check's answer");
        eq(asked[0].kind + " " + asked[0].width + " " + asked[0].base + " " + asked[0].top_finish, "endtable 98 pedestal floor_oakdark", "the choices sent");
        ok(!("top_picture" in asked[0]), "no picture sent without a photo");
        // (stage 6) from a photo: a made-up 400 by 300 picture; 100 px = 100 cm known, then 70 px wide and 40 px deep
        const pic = Object.assign(document.createElement("canvas"), {width: 400, height: 300}), pg = pic.getContext("2d");
        pg.fillStyle = "#8b5a2b"; pg.fillRect(0, 0, 400, 300); pg.fillStyle = "#d9c7a0"; pg.fillRect(200, 100, 120, 80);
        const blob = await new Promise(r => pic.toBlob(r, "image/png"));
        await StudioMaker.tablePhoto(new File([blob], "table.png", {type: "image/png"}));
        await until(() => q("#mkTbPhoto"), "the photo");
        const P = StudioMaker.state.tb.photo;
        eq(P.mode, "scale", "starts with the known length");
        const ev = (type, x, y) => { const cv = q("#mkTbPhoto"), r = cv.getBoundingClientRect(), k = r.width / P.full.width;
          cv.dispatchEvent(new PointerEvent(type, {bubbles: true, button: 0, pointerId: 1, clientX: r.left + x * k, clientY: r.top + y * k})); };
        const click = (x, y) => ev("pointerdown", x, y);
        click(10, 20); click(110, 20);
        ok(/1\.0 pixels a centimetre/.test(q("#mkTbPhotoSay").textContent), "the scale from the known length");
        eq(StudioMaker.state.tb.photo.mode, "width", "then the width");
        click(10, 60); click(80, 60);
        click(10, 90); click(10, 130);
        eq([StudioMaker.state.tb.width, StudioMaker.state.tb.depth].join(" by "), "70 by 40", "sizes read off the photo");
        await carryOn("tables");   // (from 8.37 a kept picture never came back: the page's own rules refuse to fetch one)
        await until(() => q("#mkTbPhoto"), "the photo came back with the draft");
        {
          const T = StudioMaker.state.tb;
          eq([T.photo.full.width, T.photo.full.height, T.photo.marks.width.length, T.photo.mode, T.width, T.msg], [400, 300, 2, "depth", 70, ""], "its marks and sizes too");
          P.full = T.photo.full;
        }
        q('[data-tb-mark="top_picture"]').click();
        ev("pointerdown", 210, 110); ev("pointermove", 300, 170); ev("pointerup", 300, 170);
        await until(() => q('[data-tb="top_finish"]')?.value === "photo", "the photo as the top's finish");
        ok(StudioMaker.state.tb.top_picture.startsWith("data:image/png;base64,"), "the finish kept as a picture");
        q("#mkTbCheck").click();
        await until(() => asked.length === 2 && !StudioMaker.state.tb.busy, "the second check");
        eq(asked[1].top_finish + " " + asked[1].width + " " + asked[1].depth, "photo 70 40", "the photo's sizes and finish sent");
        ok(asked[1].top_picture === StudioMaker.state.tb.top_picture && !("frame_picture" in asked[1]), "only the picked finish's picture");
        // (28 Dec 2026) one that opens: a count without cm, and what stays put is said
        const chest = q('[data-tb="kind"]'); chest.value = "drawers"; chest.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => q('[data-tb="leg"]')?.max === "6", "the chest of drawers' own sizes");
        eq(q('[data-tb="leg"]').previousElementSibling.textContent, "Rows of drawers", "how many, not centimetres");
        ok(/what opens stays where a Sim's hand goes/.test(q(".mk-tb-form .hint").textContent), "and what doesn't change with its size");
        const drawerRows = q('[data-tb="leg"]'); drawerRows.value = "9"; drawerRows.dispatchEvent(new Event("change", {bubbles: true}));
        eq(q("#mkTbFit").textContent, "Rows of drawers takes 3 to 6, so it's 6.", "no unit there either");
        // (29 Dec 2026) a bed: its legs and bedding to choose too, its mattress said to stay the game's, and no width to mark on a photo
        ok(!q('[data-tb="bedding"]') && !("bedding" in asked[1]), "bedding only for a bed");
        const bedKind = q('[data-tb="kind"]'); bedKind.value = "singlebed"; bedKind.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => q('[data-tb="bedding"]'), "the bed's own choices");
        eq([q('[data-tb="width"]').previousElementSibling.textContent, q('[data-tb="legs"]').value, q('[data-tb="bedding"]').value].join(), "Headboard height (cm),four,blue", "its sizes, legs and bedding");
        ok(/mattress, its size and its bedding stay the game's/.test(q(".mk-tb-form .hint").textContent), "and what doesn't change");
        ok(!q('[data-tb-mark="width"]') && !q('[data-tb-mark="scale"]') && q('[data-tb-mark="frame_picture"]').textContent === "Base and legs", "a photo gives only its finishes");
        const covers = q('[data-tb="bedding"]'); covers.value = "leopard"; covers.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => shapes.some(b => b.bedding === "leopard" && b.legs === "four"), "sent with its shape");
        await until(() => /90 by 234 cm on 3 tiles.*110 cm high.*sketch of the game's own/.test(q("#mkTbSay").textContent), "how much floor it takes");
        ok(q("#mkTbPut").disabled, "Put waits for the beds' own game test");
        // (2302) no legs and no posts: nothing for their width to change
        const under = q('[data-tb="legs"]'), wide = () => q('[data-tb="leg"]').disabled, pickOne = (el, v) => { el.value = v; el.dispatchEvent(new Event("change", {bubbles: true})); };
        const dead = [wide()]; pickOne(under, "solid"); dead.push(wide()); pickOne(q('[data-tb="base"]'), "slats"); dead.push(wide()); pickOne(q('[data-tb="base"]'), "plain"); pickOne(under, "four"); dead.push(wide());
        eq(dead, [false, true, false, false], "its width only where there are legs or posts");
        // (2300) the drawing's bedding is its cover's own average, not one spot's colour nor the sheets beside it
        const sheet = Object.assign(document.createElement("canvas"), {width: 100, height: 50}), sg = sheet.getContext("2d");
        sg.fillStyle = "#fff"; sg.fillRect(0, 0, 100, 50); sg.fillStyle = "#c80000"; sg.fillRect(0, 8, 33, 42); sg.fillStyle = "#0000c8"; sg.fillRect(33, 8, 33, 42);
        eq(StudioSizes.coverColour(sheet), "rgb(100,0,100)", "red and blue halves");
        // (2305) a photo reads the right way round on every side of a box a metre each way: red top left, green top right, blue bottom left
        const four = Object.assign(document.createElement("canvas"), {width: 64, height: 64}), fg = four.getContext("2d");
        for (const [c, x, y] of [["#ff0000", 0, 0], ["#00ff00", 32, 0], ["#0000ff", 0, 32], ["#ffffff", 32, 32]]) { fg.fillStyle = c; fg.fillRect(x, y, 32, 32); }
        const seenAt = (yaw, up, got = {boxes: [["top", 0, 0, 0, 1, 1, 1]], tiles: 2, deep: 2}, look = {top: four}) => {   // (which quarter is where on the side facing the viewer, or on top)
          const c9 = Object.assign(document.createElement("canvas"), {width: 300, height: 300}); StudioSizes.draw(c9, got, look, yaw, "#000");
          const d = c9.getContext("2d").getImageData(0, 0, 300, 300).data, on = [];
          for (let y = 0; y < 300; y++) for (let x = 0; x < 300; x++) if (d[4 * (300 * y + x) + 3] > 250) on.push([x, y]);
          const xs = on.map(p => p[0]), ys = on.map(p => p[1]), L = Math.min(...xs), W = Math.max(...xs) - L, T = Math.min(...ys), H = Math.max(...ys) - T, edge = Math.sin(0.42) / (Math.sin(0.42) + Math.cos(0.42));   // (how much of it is the top)
          const name = (fx, fy) => { const o = 4 * (300 * Math.round(T + H * (up ? fy * edge : edge + fy * (1 - edge))) + Math.round(L + W * fx)), [r, g2, b] = d.slice(o, o + 3); return r > 120 && g2 < 60 ? "R" : g2 > 120 && r < 60 ? "G" : b > 120 && r < 60 ? "B" : "W"; };
          return [name(0.25, 0.25), name(0.75, 0.25), name(0.25, 0.75), name(0.75, 0.75)].join("");
        };
        eq([0, 1, 2, 3].map(n => seenAt(n * Math.PI / 2, false)), ["RGBW", "RGBW", "RGBW", "RGBW"], "each side");
        eq(seenAt(0, true), "RGBW", "and the top, from the front");
        // (2322) a photo has its middle on the piece's: whole on a box round a tile's middle, where a finish of the game's, as before, joins there
        const round = (yaw, up, photo) => seenAt(yaw, up, {boxes: [["top", -0.5, -0.5, 0, 0.5, 0.5, 1]], tiles: 1, middle: [0, 0, 0.5]}, {top: four, photo: {top: photo}});
        eq([0, 1, 2, 3].map(n => round(n * Math.PI / 2, false, true)).concat(round(0, true, true)), Array(5).fill("RGBW"), "a photo, each side and the top");
        eq([round(0, false, false), round(0, true, false)], ["GRWB", "WBGR"], "a finish of the game's");
        await carryOn("tables");
        await until(() => q('[data-tb="bedding"]')?.value === "leopard", "a draft keeps its bedding");
        // two boxes that can't hide each other (above it but behind it) say nothing, so what covers the drawers' inside comes after it
        const drawn = (...b) => StudioSizes.ordered(b, [0.5, 0.7, 0.5]).map(x => x[0]).join("");
        eq([drawn(["a", 0, 0, 0, 1, 1, 1], ["b", 0, 0, 1, 1, 1, 2]), drawn(["b", 0, 1, 0, 1, 2, 1], ["a", 0, 0, 0, 1, 1, 1]), drawn(["c", 0, 1, 0, 1, 2, 1], ["d", 0, 0, 1, 1, 1, 2])].join(), "ab,ab,cd", "furthest first");
        q("#mkHome").click();
        await until(() => q('#studioMaker [data-mk-kind="tables"]'), "back to the start");
      } finally {
        window.fetch = realFetch;
        if (q("#mkClose")) { q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    });
    await check("(8.35) Make for the game: while a table goes in, Close and All kinds wait; after, where Undo is", async () => {
      const info = {kinds: [{key: "endtable", label: "End table", height: 80}], finishes: [["floor_ash", "Ash"]], bases: ["four"],
                    sizes: {width: [30, 98], depth: [30, 98], top: [2, 8], leg: [3, 12]}, price: [10, 5000], tested: true};
      const realFetch = window.fetch, realAsk = window.ask;
      let done = null, asked = null;
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u).startsWith("/api/studio/tables.json")) return reply(info);
        if (String(u).startsWith("/api/memorypeak")) return reply({});
        if (String(u) === "/api/studio/tables/put") return new Promise(r => { done = () => r(new Response(JSON.stringify({file: "Sims 2 Tracker End table.package"}), {headers: {"Content-Type": "application/json"}})); });
        return realFetch(u, o, ...a);
      };
      window.ask = async o => { asked = o; return true; };
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        if (q("#mkHome") && !q("#mkHome").hidden) { q("#mkHome").click(); await until(() => q("#studioMaker [data-mk-kind]"), "back to the start"); }
        q('#studioMaker [data-mk-kind="tables"]').click();
        await until(() => q("#mkTbPut") && !q("#mkTbPut").disabled, "the tables form, Put ready");
        const w = q('[data-tb="width"]'); w.value = "60"; w.dispatchEvent(new Event("change", {bubbles: true}));
        q("#mkTbPut").click();
        await until(() => done, "the put under way");
        ok(/It goes in your Downloads folder, in Sims 2 Tracker made\. The Sims 2 must be closed\. Undo takes it out again\./.test(asked.html), "(8.35) the question says where it goes: " + asked.html);
        ok(q("#mkClose").disabled && q("#mkHome").disabled && q("#mkClose").title === "Wait until it's in the game", "Close and All kinds wait");
        key("Escape", q("#studioMaker"));
        ok(q("#studioMaker"), "and Esc doesn't close it");
        done();
        await until(() => /Saved as “Sims 2 Tracker End table”/.test(q(".mk-tb-form").textContent), "saved");
        ok(/Undo is under You've made\./.test(q(".mk-tb-form").textContent), "where Undo is");
        ok(!q("#mkClose").disabled && q("#mkClose").title === "Close Make for the game" && !StudioMaker.state.dirty, "Close back, nothing left to lose");
      } finally {
        window.fetch = realFetch; window.ask = realAsk;
        if (done) done();
        if (q("#mkClose")) { await until(() => !q("#mkClose").disabled, "Close back"); q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    });
    await check("Studio: (Phase 6 stage 6) decor from a photo in Make for the game", async () => {
      const info = {height: [5, 200], detail: [200, 2000], width: [2, 100], price: [10, 5000], tested: false, model: {here: false, offered: false, mb: 513}};
      const shape = {pos: [[-10, 0, 0], [10, 0, 0], [0, 8, 45], [0, -8, 45]], uv: [[0, 1], [0.5, 1], [0.25, 0], [0.75, 0]],
                     faces: [0, 1, 2, 1, 0, 3], triangles: 2, height: 45, across: [20, 16]};
      const realFetch = window.fetch, asked = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      window.fetch = (u, o, ...a) => {
        if (String(u).startsWith("/api/studio/decor.json")) return reply(info);
        if (String(u) === "/api/studio/decor/shape") { asked.push(["shape", JSON.parse(o.body)]); return reply(shape); }
        if (String(u) === "/api/studio/decor/check") { asked.push(["check", JSON.parse(o.body)]); return reply({ok: true, problems: [], size: 92160, resources: 35, height: 45, cost: 1000, tested: false}); }
        return realFetch(u, o, ...a);
      };
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        if (q("#mkHome") && !q("#mkHome").hidden) { q("#mkHome").click(); await until(() => q("#studioMaker [data-mk-kind]"), "back to the start"); }
        const card = q('#studioMaker [data-mk-kind="decor"]');
        ok(card && !/Needs a game test/.test(card.textContent), "a card in Homes, ready since 8.24 (the 19 Dec late sitting)");
        card.click();
        await until(() => q("#mkDcView"), "the decor form");
        ok(q("#mkDcPut").disabled && q("#mkDcShape").disabled, "nothing to shape or put yet");
        ok(!q('[data-dc="way"] option[value="model"]') && /isn't offered yet/.test(q(".mk-decor").textContent), "no model offered, and it says so");
        // a made-up photo: a light vase shape on a dark ground; the outline goes round it and closes on its first point
        const pic = Object.assign(document.createElement("canvas"), {width: 400, height: 400}), pg = pic.getContext("2d");
        pg.fillStyle = "#303030"; pg.fillRect(0, 0, 400, 400); pg.fillStyle = "#c08040"; pg.fillRect(150, 100, 100, 200);
        const blob = await new Promise(r => pic.toBlob(r, "image/png"));
        await StudioMaker.decorPhoto(new File([blob], "vase.png", {type: "image/png"}));
        await until(() => q("#mkDcPhoto"), "the photo");
        const click = (x, y) => { const cv = q("#mkDcPhoto"), r = cv.getBoundingClientRect(), k = r.width / 400;
          cv.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, button: 0, pointerId: 1, clientX: r.left + x * k, clientY: r.top + y * k})); };
        ok(q("#mkDcBack").disabled && !StudioMaker.state.dirty, "(8.35) nothing to take back yet, nothing to lose");
        for (const [x, y] of [[150, 100], [250, 100], [250, 300], [150, 300]]) click(x, y);
        ok(!StudioMaker.state.dc.closed && /first point again/.test(q("#mkDcPhotoSay").textContent), "open until the first point");
        ok(StudioMaker.state.dirty, "(8.35) an outline drawn: Close and All kinds ask first");
        eq(document.activeElement, q("#mkDcPhoto"), "(8.35) the photo keeps the keys after a click");
        click(200, 200);
        q("#mkDcBack").click();
        eq(StudioMaker.state.dc.outline.length, 4, "(8.35) Take back a point");
        click(200, 200);
        key("Backspace", q("#mkDcPhoto"));
        eq(StudioMaker.state.dc.outline.length, 4, "(8.35) and Backspace on the photo");
        click(151, 101);
        await until(() => StudioMaker.state.dc.closed && !q("#mkDcShape").disabled, "the outline closed");
        q('[data-dc="height"]').value = "45"; q('[data-dc="height"]').dispatchEvent(new Event("change", {bubbles: true}));
        q("#mkDcShape").click();
        await until(() => asked.length === 1 && StudioMaker.state.dc.shape && !StudioMaker.state.dc.busy, "the shape");
        const b = asked[0][1];
        eq(b.way + " " + b.height + " " + b.width, "turned 45 23", "turned from the outline, its width in proportion (100 by 200 px)");
        ok(b.profile.length >= 20 && b.profile.every(([r, z]) => r === 1 && z >= 0 && z <= 1), "the outline's profile: straight sides, the widest 1");
        ok(!("picture" in b) && !("grid" in b), "only the shape asked for");
        eq(q("#mkDcSay").textContent, "45 cm tall, 20 by 16 cm across, 2 triangles. Drag to turn it.", "the shape's line");
        const v = q("#mkDcView"), px = v.getContext("2d").getImageData(v.width / 2, v.height / 2, 1, 1).data;
        ok(px[3] > 0, "the shape drawn");
        q("#mkDcCheck").click();
        await until(() => StudioMaker.state.dc.check && !StudioMaker.state.dc.busy, "the check");
        const c = asked[1][1];
        ok(asked[1][0] === "check" && c.picture.startsWith("data:image/png;base64,") && c.price === 60 && c.way === "turned", "the picture, price and shape sent");
        const bytes = Uint8Array.from(atob(c.picture.split(",")[1]), ch => ch.charCodeAt(0));
        const img = await createImageBitmap(new Blob([bytes], {type: "image/png"}));
        eq(img.width + "x" + img.height, "256x256", "the picture of it at 256");
        const cv2 = Object.assign(document.createElement("canvas"), {width: 256, height: 256}), g2 = cv2.getContext("2d");
        g2.drawImage(img, 0, 0);
        const mid = g2.getImageData(128, 128, 1, 1).data;
        ok(Math.abs(mid[0] - 0xc0) < 8 && Math.abs(mid[2] - 0x40) < 8, "cut to the outline: the vase's colour");
        ok(/Checked: 35 parts/.test(q(".mk-decor").textContent), "the check's answer");
        q('[data-dc="turn"]').value = "90"; q('[data-dc="turn"]').dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => asked.length === 3 && !StudioMaker.state.dc.busy, "a change makes the shape again");
        eq(asked[2][1].turn, 90, "with the new turn");
        q("#mkHome").click();
        await until(() => q('#studioMaker [data-mk-kind="decor"]'), "back to the start");
      } finally {
        window.fetch = realFetch;
        if (q("#mkClose")) { q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    });
    await check("Studio: (Phase 6 stage 6) the photo-to-3D model: named, sized and credited, got on a click, then offered", async () => {
      const model = {here: false, offered: true, mb: 514, job: {state: "idle"}};
      const info = {height: [5, 200], detail: [200, 2000], width: [2, 100], price: [10, 5000], tested: false, model};
      const realFetch = window.fetch, asked = [];
      const reply = v => Promise.resolve(new Response(JSON.stringify(v), {headers: {"Content-Type": "application/json"}}));
      let calls = 0;
      window.fetch = (u, o, ...a) => {
        if (String(u).startsWith("/api/studio/decor.json")) {
          calls++;
          return reply(Object.assign({}, info, {model: calls === 1 ? model : calls === 2 ? {...model, job: {state: "running", progress: 0.5}} : {...model, here: true, job: {state: "done", progress: 1}}}));
        }
        if (String(u) === "/api/studio/decor/model/get") { asked.push(JSON.parse(o.body)); return reply({job: {state: "running", progress: 0}}); }
        return realFetch(u, o, ...a);
      };
      try {
        if (!q("#studioMaker")) { q("#makerBtn").click(); await until(() => q("#studioMaker") && typeof StudioMaker?.open === "function", "Make for the game"); }
        if (q("#mkHome") && !q("#mkHome").hidden) { q("#mkHome").click(); await until(() => q("#studioMaker [data-mk-kind]"), "back to the start"); }
        Object.defineProperty(navigator, "gpu", {configurable: true, value: {requestAdapter: async () => ({})}});   // (a graphics card, which the test window hasn't)
        q('#studioMaker [data-mk-kind="decor"]').click();
        await until(() => q("#mkDcModel"), "the model's question");
        const words = q("#mkDcModelBox").textContent;
        ok(/TripoSR \(Stability AI and Tripo AI, MIT licence\)/.test(words) && /DINO.*Apache 2\.0/.test(words) && /ONNX Runtime Web \(Microsoft, MIT\)/.test(words)
           && /release models-2/.test(words), words);
        ok(/^A photo-to-3D model can shape things that aren't round\. It's 514 MB, downloaded once from the tracker's GitHub, and stays on this PC\./.test(words)
           && q("#mkDcModelBox details summary")?.textContent === "More about this", "(8.35) a plain sentence first, the names under More about this: " + words);
        ok(!q('[data-dc="way"] option[value="model"]'), "not a way to shape yet");
        q("#mkDcModel").click();
        await until(() => asked.length && /Downloading the photo-to-3D model/.test(q("#mkDcModelBox")?.textContent || ""), "the download under way");
        eq(asked, [{}], "asked once, with nothing else");
        await until(() => q('[data-dc="way"] option[value="model"]'), "offered once it's here", 8000);
        ok(!q("#mkDcModelBox"), "the question gone");
      } finally {
        window.fetch = realFetch; delete navigator.gpu;
        if (q("#mkClose")) { q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      }
    });
    await check("Studio: Make for the game's layers: patterns, the player's picture and paint, and the 3D view's ids moved", async () => {
      if (!window.StudioMaker) { q("#makerBtn").click(); await until(() => q("#studioMaker"), "Make for the game"); q("#mkClose").click(); await until(() => !q("#studioMaker"), "closed"); }
      const MK = StudioMaker, r = MK.fresh("#204060");
      eq(MK.layerOf(r, 0), null, "a plain colour has no layer");
      r.pattern = {kind: "stripes", colour: "#ff0000", size: 32};
      const lay = MK.layerOf(r, 0), d = lay.getContext("2d").getImageData(0, 0, lay.width, lay.height).data;
      eq([lay.width, lay.height], [256, 256], "the layer is the picture's size (256 without a plan)");
      ok(d[3] === 255 && d[0] === 255 && d[4 * 20 + 3] === 0, "stripes: red, then see-through");
      for (const kind of ["checks", "dots"]) {
        r.pattern.kind = kind;
        const px = MK.layerOf(r, 0).getContext("2d").getImageData(0, 0, 256, 256).data;
        let on = 0;
        for (let i = 3; i < px.length; i += 4) on += px[i] > 0;
        ok(on > 256 * 256 * 0.1 && on < 256 * 256 * 0.9, `${kind} cover part of the picture (${on})`);
      }
      // (Phase 5, P6) a default replacement in Downloads for the same item is named in Checks and with Put in the game
      const was = MK.state.check;
      MK.state.check = {ok: true, size: 2048, kinds: {}, needs: 0, problems: [], replaced_by: [{file: "Hair\\x.package", name: "Smooth <b>hair</b>"}]};
      const tab = MK.checksTab();
      ok(/A mod in your Downloads changes this item.*So the game may not show your colour: “Smooth &lt;b&gt;hair&lt;\/b&gt;”\./.test(tab), "the mod named in Checks, its name escaped: " + tab);
      MK.state.check = {...MK.state.check, replaced_by: []};
      ok(!/A mod in your Downloads/.test(MK.checksTab()), "nothing said without one");
      MK.state.check = was;
      ok(/^<p class="sc-err mk-replaced">A mod in your Downloads changes this item, so the game may not show your colour: “A”, “B”\.<\/p>$/.test(MK.replacedLine([{name: "A"}, {name: "B"}])), "the line with Put in the game and after saving");
      // (Phase 6) a photo in a painting fills its picture's area, turned and mirrored to stand upright
      const plan0 = MK.state.plan, photo = Object.assign(document.createElement("canvas"), {width: 40, height: 20}), pg = photo.getContext("2d");
      pg.fillStyle = "#ff0000"; pg.fillRect(0, 0, 20, 20); pg.fillStyle = "#0000ff"; pg.fillRect(20, 0, 20, 20);
      const p = MK.fresh("#204060");
      p.picture = {img: photo, scale: 100, opacity: 100, x: 50, y: 50};
      const at = (painting, x, y) => { MK.state.plan = {painting, textures: [{size: [256, 256]}]}; return [...MK.layerOf(p, 0).getContext("2d").getImageData(x, y, 1, 1).data]; };
      const box = [0.25, 0, 0.75, 1], red = [255, 0, 0, 255], blue = [0, 0, 255, 255];
      eq([at({part: 0, box, turn: 0, mirror: false}, 70, 128), at({part: 0, box, turn: 0, mirror: false}, 186, 128), at({part: 0, box, turn: 0, mirror: false}, 20, 128)[3]], [red, blue, 0], "upright: left red, right blue, nothing outside its area");
      eq([at({part: 0, box, turn: 0, mirror: true}, 70, 128), at({part: 0, box, turn: 0, mirror: true}, 186, 128)], [blue, red], "mirrored: the other way round");
      eq([at({part: 0, box, turn: 90, mirror: false}, 128, 30), at({part: 0, box, turn: 90, mirror: false}, 128, 226)], [red, blue], "turned 90: its left at the top");
      eq([at({part: 0, box, turn: 270, mirror: false}, 128, 30), at({part: 0, box, turn: 270, mirror: false}, 128, 226)], [blue, red], "turned 270: its left at the bottom");
      eq(at({part: 1, box, turn: 90, mirror: false}, 20, 128), red, "another part: the whole picture, as before");
      MK.state.plan = plan0;
      const st = {body: {parts: [{mesh: {pos: "a-1"}, tex: "t-a"}, {mesh: {pos: "x"}, tex: {coat: [["t-a", "t-m", 1]]}}]}, hair: {tex: ["h-b", "t-a"]}};
      eq(MK.remap(st, new Map([["t-a", "mk1-0"], ["h-b", "mk1-1"]])), {body: {parts: [{mesh: {pos: "a-1"}, tex: "mk1-0"}, {mesh: {pos: "x"}, tex: {coat: [["mk1-0", "t-m", 1]]}}]}, hair: {tex: ["mk1-1", "mk1-0"]}},
         "every texture id moved, meshes left alone");
      const cv = Object.assign(document.createElement("canvas"), {width: 20, height: 20}), g = cv.getContext("2d");
      g.fillStyle = "#336699"; g.fillRect(0, 0, 20, 20);
      eq(MK.colourAt(g, 10, 10, 20, 20), "#336699", "a photo's colour at a point");
    });
    await check("Studio: Scene's File menu opens Make for the game", async () => {
      await Studio.scene({});
      await until(() => sceneOpen() && q("#scRecolour"), "Scene");
      ok(/Make for the game/.test(q("#scRecolour").textContent), "the menu says Make for the game");
      q("#scMoreMenu").click(); q("#scRecolour").click();
      await until(() => q("#studioMaker"), "Make for the game over Scene");
      q("#mkClose").click();
      await until(() => !q("#studioMaker"), "closed again");
      ok(sceneOpen(), "Scene is still open under it");
      await closeScene();
    });
    // ---- (1.07) the video editor (videoedit.js)
    const veLoad = () => window.StudioVideos ? Promise.resolve() : new Promise((done, fail) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/videoedit.js", onload: done, onerror: () => fail(new Error("videoedit.js didn't load"))})));
    const veCard = (id, bg, len, join = {k: "xfade", d: 0.5}, more = {}) => ({id, kind: "card", m: "", name: `Card ${bg}`, len: 60, in: 0, out: len, join, cam: "none", vol: 1, sound: false, text: "", text2: "", font: "plain", colour: "white", bg, ...more});
    const vePx = (g, x, y) => [...g.getImageData(x, y, 1, 1).data].slice(0, 3);
    const veNear = (got, want, tol, what) => ok(got.every((v, i) => Math.abs(v - want[i]) <= tol), `${what}: got ${got}, wanted about ${want}`);
    await check("Studio: 1.07 the shared MP4 writer gives the music video maker's bytes", async () => {
      // (mp4write.js: the same inputs gave these SHA-256s from musicvideo.js's own code before it moved, 12 Dec 2026)
      if (!window.StudioMp4) await new Promise((done, fail) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/mp4write.js", onload: done, onerror: () => fail(new Error("mp4write.js didn't load"))})));
      const M = StudioMp4, hex = async b => [...new Uint8Array(await crypto.subtle.digest("SHA-256", b))].map(x => x.toString(16).padStart(2, "0")).join("");
      const cases = [
        [{W: 1920, H: 1080, fps: 30, durMs: 12340, sizes: [5000, 120, 130, 7000, 99], keys: [1, 4], video0: 900, avcC: Uint8Array.from([1, 100, 0, 40, 255, 225, 0, 4, 1, 2, 3, 4]), sound: null, mdatAt: 32}, "e1784818f285d6078da574fbc77e41f6028c3e6462802ac2b6f6044e9c77e03f", 13249],
        [{W: 1280, H: 720, fps: 30, durMs: 3500, sizes: [10, 20, 30], keys: [1], video0: 444, avcC: Uint8Array.from([1, 66, 224, 40]), sound: {ts: 48000, sizes: [7, 8, 9], durs: [[2, 1024], [1, 512]], stsd: [0, 0, 0, 16, 115, 116, 115, 100, 0, 0, 0, 0, 0, 0, 0, 0], elst: null}, mdatAt: 32}, "9c3eb8e533537469754d66402efcda5dd7aedf6e250f1fa38596fa15c9018646", 504],
        [{W: 1280, H: 720, fps: 30, durMs: 3500, sizes: [10, 20, 30], keys: [1], video0: 444, avcC: Uint8Array.from([1, 66, 224, 40]), sound: {ts: 44100, sizes: [7, 8], durs: [[2, 1024]], stsd: [0, 0, 0, 8, 115, 116, 115, 100], elst: [{dur: 3000, media: 2048}]}, mdatAt: 32}, "1f356e0dd23a532670436e0ec4a649665a6b56f284cb258e026cbcbe97843e2d", 504]];
      for (const [i, [c, want, end]] of cases.entries()) {
        const r = M.moovFor(c);
        eq([await hex(r.moov), r.mdatEnd], [want, end], `index ${i + 1}`);
      }
      eq([await hex(M.head()), M.ftyp().length], ["065084f0e33d2e937787e55eb84c796cfa91273602b5e274933f174b00c96ede", 32], "the file's start");
    });
    await check("Studio: 1.07 video editor: the timing model and the picture", async () => {
      await veLoad();
      const SV = StudioVideos, c = (id, inn, out, join) => ({id, kind: "scene", m: "0123456789abcdef.mp4", len: 20, in: inn, out, join});
      const L = SV.layout({clips: [c("a", 0, 4, {k: "slide", d: 2}), c("b", 1, 3, {k: "xfade", d: 0.5}), c("c", 0, 6, {k: "xfade", d: 3}), c("d", 2, 3, {k: "cut", d: 1}), c("e", 0, 2, {k: "black", d: 1})]});
      eq(L.clips.map(x => [x.start, x.end, x.inO, x.outO]), [[0, 4, 0, 0.5], [3.5, 5.5, 0.5, 1], [4.5, 10.5, 1, 0], [10.5, 11.5, 0, 0], [11.5, 13.5, 0, 0]], "starts, ends and overlaps");
      eq(L.total, 13.5, "the length");
      eq(SV.layout({clips: []}).total, 0, "no clips");
      eq(SV.mediaUrl("0123456789abcdef", "fedcba9876543210.mp4"), "/api/studio/edit/media?id=0123456789abcdef&m=fedcba9876543210.mp4", "a clip's address");
      const cv = document.createElement("canvas"); cv.width = 320; cv.height = 180;
      const g = cv.getContext("2d", {willReadFrequently: true}), at = (p, t) => { SV.drawAt(g, 320, 180, p, t, null); return vePx(g, 160, 90); };
      const p = {start: "cut", end: "cut", clips: [veCard("c1", "pink", 4), veCard("c2", "blue", 4, {k: "xfade", d: 1})], titles: [], sounds: []};
      veNear(at(p, 1), [194, 87, 127], 2, "a card's colour");
      veNear(at(p, 3.5), [112, 72, 114], 6, "half-way through a cross-fade, the two mixed");
      veNear(at(p, 5), [30, 58, 102], 2, "the next card");
      veNear(at({...p, start: "fade"}, 0), [0, 0, 0], 1, "fading in from black at the start");
      veNear(at({...p, end: "fade"}, 6.999), [0, 0, 0], 3, "faded out to black at the end");
      const dip = {...p, clips: [p.clips[0], {...p.clips[1], join: {k: "white", d: 1}}]};
      veNear(at(dip, 3.999), [255, 255, 255], 3, "through white: white at the join");
      veNear(at(dip, 3.75), [224, 171, 191], 8, "through white: half-way there");
      const slide = {...p, clips: [p.clips[0], {...p.clips[1], join: {k: "slide", d: 1}}]};
      SV.drawAt(g, 320, 180, slide, 3.5, null);
      ok(vePx(g, 80, 90)[0] > 180 && vePx(g, 240, 90)[2] > 90 && vePx(g, 240, 90)[0] < 40, "a slide: the old clip leaving on the left, the new one coming in on the right");
      // a picture: whole, over a blurred, darker copy of itself
      const sq = document.createElement("canvas"); sq.width = sq.height = 90;
      const sg = sq.getContext("2d"); sg.fillStyle = "#00ff00"; sg.fillRect(0, 0, 90, 90);
      SV.drawAt(g, 320, 180, {start: "cut", end: "cut", clips: [{id: "p1", kind: "pic", m: "0123456789abcdef.jpg", len: 60, in: 0, out: 4, cam: "none"}], titles: []}, 1, () => sq);
      ok(vePx(g, 160, 90)[1] > 240 && vePx(g, 10, 90)[1] > 30 && vePx(g, 10, 90)[1] < 150, `a picture whole over a darker copy (${vePx(g, 160, 90)}, ${vePx(g, 10, 90)})`);
      // a title over the picture: drawn in its colour while it shows, and not after
      const yellow = () => { const d = g.getImageData(0, 0, 320, 180).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 200 && d[i + 1] > 170 && d[i + 2] < 120) n++; return n; };
      const tp = {...p, titles: [{id: "f0000001", at: 0.5, dur: 2, text: "HELLO THERE", text2: "", style: "mid", font: "bold", colour: "yellow", fade: true}]};
      SV.drawAt(g, 320, 180, tp, 1.5, null); ok(yellow() > 200, "the title in yellow while it shows");
      SV.drawAt(g, 320, 180, tp, 2.6, null); eq(yellow(), 0, "no title after it");
      // the sound's loudness follows the joins and the video's fades
      const sp = {start: "fade", end: "fade", clips: [{...c("a", 0, 4), sound: true, vol: 1}, {...c("b", 0, 4, {k: "xfade", d: 1}), sound: true, vol: 0.5}]};
      eq([SV.clipGain(sp, 0, 0.25), SV.clipGain(sp, 0, 2), SV.clipGain(sp, 0, 3.5), SV.clipGain(sp, 1, 3.5)], [0.5, 1, 0.5, 0.25], "a clip's own sound at its fades");
    });
    await check("8.45 video editor: speed, volume that changes and two pictures at once, in the one timing model and picture", async () => {
      await veLoad();
      const SV = StudioVideos, c = (id, inn, out, more = {}) => ({id, kind: "vid", m: "0123456789abcdef.mp4", len: 20, in: inn, out, join: {k: "cut", d: 1}, sound: true, vol: 1, ...more});
      const L = SV.layout({clips: [c("a", 2, 6, {speed: 0.5}), c("b", 0, 8, {speed: 2}), c("d", 0, 1)]});
      eq(L.clips.map(x => [x.start, x.len]), [[0, 8], [8, 4], [12, 1]], "half speed lasts twice as long, twice the speed half");
      const cv = document.createElement("canvas"); cv.width = 320; cv.height = 180;
      const g = cv.getContext("2d", {willReadFrequently: true}), asked = [], P = clips => ({start: "cut", end: "cut", clips, titles: [], sounds: []});
      const flat = col => { const s = document.createElement("canvas"); s.width = 320; s.height = 180; const q = s.getContext("2d"); q.fillStyle = col; q.fillRect(0, 0, 320, 180); return s; };
      const red = flat("#ff0000"), blue = flat("#0000ff"), frame = q => (asked.push([q.id]), q.id === "z" ? blue : red);
      const seen = []; SV.drawAt(g, 320, 180, P([c("a", 2, 6, {speed: 0.5})]), 3, (q, lt) => { seen.push(lt); return red; }); eq(seen, [3.5], "3 s in at half speed: 1.5 s into its part");
      // volume by time: a straight line between the moments, in the media's own seconds
      const v = c("a", 2, 6, {speed: 0.5, vary: [[2, 1], [4, 0], [6, 0.5]]});
      eq([0, 2, 4, 6].map(t => +SV.clipGain(P([v]), 0, t).toFixed(3)), [1, 0.5, 0, 0.25], "down and up again");
      eq(+SV.soundGain({clips: [c("a", 0, 10)], end: "cut", start: "cut"}, {at: 1, in: 5, dur: 4, vary: [[5, 0.2], [9, 1]], fade: false}, 3).toFixed(3), 0.6, "a piece of music's too");
      const pair = (place, more = {}) => P([c("a", 0, 4, {pair: {id: "z", kind: "vid", m: "fedcba9876543210.mp4", len: 9, in: 1, out: 3, sound: true, vol: 0.5, place, ...more}})]);
      SV.drawAt(g, 320, 180, pair("right"), 1, frame); veNear(vePx(g, 60, 90), [255, 0, 0], 3, "this one on the left"); veNear(vePx(g, 260, 90), [0, 0, 255], 3, "the other on the right");
      SV.drawAt(g, 320, 180, pair("bottom"), 1, frame); veNear(vePx(g, 160, 40), [255, 0, 0], 3, "on top"); veNear(vePx(g, 160, 140), [0, 0, 255], 3, "below");
      SV.drawAt(g, 320, 180, pair("br"), 1, frame); veNear(vePx(g, 160, 60), [255, 0, 0], 3, "the whole picture"); veNear(vePx(g, 260, 145), [0, 0, 255], 3, "a small one over it");
      eq([SV.pairGain(pair("br"), 0, 1), SV.pairGain(pair("br"), 0, 2.5)], [0.5, 0], "its sound, until its part runs out");
    });
    await check("8.45 video editor: the panel's speed, volume by time, the next clip beside this one, and several moved together", async () => {
      const cards = [k37Card("c0000001", "pink", 2, {k: "cut", d: 0.5}), k37Card("c0000002", "blue", 2, {k: "cut", d: 0.5}), k37Card("c0000003", "green", 2, {k: "cut", d: 0.5}), k37Card("c0000004", "grey", 2, {k: "cut", d: 0.5})];
      await k37Video(cards, async (V, root) => {
        const K = StudioVideos.kit, ids = () => V.project.clips.map(c => c.id.slice(-1)).join(""), rows = q("#veRows"), field = f => q(`#vePanel [data-f="${f}"]`);
        const set = (f, v) => { const el = field(f); ok(el, "the field " + f + ": " + q("#vePanel").textContent.slice(0, 300)); el.value = v; el.dispatchEvent(new Event("change", {bubbles: true})); };
        // several clips at once: picked with Shift-click, dragged as a block
        K.manyToggle("clip", "c0000001"); K.manyToggle("clip", "c0000002");
        const el = q('#veRows [data-ve="clip:c0000001"]'), r = el.getBoundingClientRect(), pt = (x, type) => new PointerEvent(type, {bubbles: true, button: 0, pointerId: 1, clientX: x, clientY: r.top + 5});
        el.dispatchEvent(pt(r.left + 12, "pointerdown")); rows.dispatchEvent(pt(r.left + 12 + 1.5 * V.pps, "pointermove")); rows.dispatchEvent(pt(r.left + 12 + 1.5 * V.pps, "pointerup"));
        eq(ids(), "3124", "both moved past the third, still in order"); ok(V.many?.size === 2, "still chosen");
        K.undo(); eq(ids(), "1234", "one Undo puts both back");
        K.manyToggle("clip", "c0000002"); K.manyToggle("clip", "c0000003"); V.many = new Set(["clip:c0000002", "clip:c0000003"]); K.manyNudge(1); eq(ids(), "1423", "Alt and an arrow: one place on");
        K.undo(); V.many = null;
        K.change(p => { p.titles = [{id: "f0000001", at: 1, dur: 1, text: "A", text2: "", style: "mid", font: "plain", colour: "white", fade: true}, {id: "f0000002", at: 3, dur: 1, text: "B", text2: "", style: "mid", font: "plain", colour: "white", fade: true}]; });
        V.many = new Set(["title:f0000001", "title:f0000002"]); for (let i = 0; i < 12; i++) K.manyNudge(-1);
        eq(V.project.titles.map(t => +t.at.toFixed(2)), [0, 2], "titles together, as far as the first can go"); V.many = null;
        // two at once
        K.change(p => { p.clips[1] = {...p.clips[1], kind: "vid", m: "0123456789abcdef.mp4", len: 10, in: 0, out: 4, sound: true, text: undefined}; p.clips[2] = {...p.clips[2], kind: "vid", m: "fedcba9876543210.mp4", len: 10, in: 0, out: 3, sound: true}; });
        K.select("clip", "c0000002");
        set("c.speed", "0.5"); eq([V.project.clips[1].speed, StudioVideos.layout(V.project).clips[1].len], [0.5, 8], "half speed from the panel");
        q('#vePanel [data-act="pairon"]').click(); eq([ids(), V.project.clips[1].pair.id.slice(-1), V.project.clips[1].pair.place], ["124", "3", "right"], "the next clip shows with it");
        ok(/shorter than this clip/.test(q("#vePanel").textContent), "said when it's shorter");
        set("c.place", "br"); eq(V.project.clips[1].pair.place, "br", "moved to a corner");
        K.seek(5); K.split(); eq([V.project.clips.length, V.project.clips[1].out, V.project.clips[2].in, "pair" in V.project.clips[2]], [4, 1.5, 1.5, false], "split in slowed time; the second had ended");
        K.undo(); K.select("clip", "c0000002");
        // volume by time
        K.seek(4); q('#vePanel [data-act="varyadd"]').click(); eq(V.project.clips[1].vary, [[0, 1], [1, 1], [4, 1]], "the volume at the red line, and at both ends");
        const v1 = field("c.vary1"); v1.value = 20; v1.dispatchEvent(new Event("input", {bubbles: true})); v1.dispatchEvent(new Event("change", {bubbles: true})); eq(V.project.clips[1].vary[1], [1, 0.2], "turned down there");
        q('#vePanel [data-act="varygo:2"]').click(); ok(Math.abs(V.t - 10) < 1e-6, "its time goes there: " + V.t);
        const r2 = await api("/api/studio/edit/save", {id: StudioVideos.lastId, project: V.project}); ok(!r2.error, "the tracker keeps all of it: " + r2.error);
        q('#vePanel [data-act="pairoff"]').click(); eq([ids(), "pair" in V.project.clips[1]], ["1234", false], "two clips again");
      });
    });
    await check("8.45 video editor: cuts put on the beat of the music", async () => {
      const cards = [k37Card("c0000001", "pink", 2.1, {k: "cut", d: 0.5}), k37Card("c0000002", "blue", 1.8, {k: "cut", d: 0.5}), k37Card("c0000003", "green", 3, {k: "cut", d: 0.5})];
      await k37Video(cards, async V => {
        const K = StudioVideos.kit, src = "own:0123456789abcdef";
        K.change(p => { p.sounds = [{id: "50000001", row: "music", src, name: "Song", at: 0.25, in: 1, dur: 6, len: 60, vol: 0.8, fade: false}]; });
        K.select("sound", "50000001"); ok(q('#vePanel [data-act="beatfind"]'), "offered for music");
        V.beats = new Map([[src, {bpm: 120, beats: Array.from({length: 40}, (_, i) => i * 0.5)}]]); K.select("sound", "50000001");
        ok(/120 beats a minute/.test(q("#vePanel").textContent) && qa("#veRows .ve-beat").length === 13, "marked on its bar: " + qa("#veRows .ve-beat").length);
        eq(K.snapBy([1.24], "", null)?.at, 1.25, "a drag snaps to a beat");
        q('#vePanel [data-act="beatcut"]').click();
        eq(StudioVideos.layout(V.project).clips.map(x => +x.end.toFixed(3)).slice(0, 2), [2.25, 3.75], "each cut on its nearest beat");
        V.beats.set(src, null); K.select("sound", "50000001"); ok(/No steady beat/.test(q("#vePanel").textContent), "said when there's none");
      });
    });
    let veId = "";
    await check("Studio: 1.07 video editor opens over Scene with a video kept by the tracker", async () => {
      await veLoad();
      await Studio.scene({});
      await until(() => sceneOpen(), "Scene");
      const r = await api("/api/studio/edit/save", {project: {v: 1, name: "Check video", join: {k: "xfade", d: 0.5}, start: "fade", end: "fade", size: "720", clips: [veCard("c0000001", "pink", 4), veCard("c0000002", "blue", 4)], titles: [], sounds: []}});
      veId = r.id;
      await StudioVideos.open({id: veId});
      const V = StudioVideos.state;
      await until(() => StudioVideos.isOpen && V.project?.name === "Check video", "the editor with the video");
      ok(q("#studioScene #studioVideos") && !q("#studioVideos").hidden, "the editor over Scene, inside its window");
      eq(qa("#veRows .ve-clip").length, 2, "two clips on the timeline");
      eq(qa("#veRows .ve-join").length, 1, "one join between them");
      eq(q("#veNameBtn").textContent, "Check video", "its name in the top bar");
      ok(/of 0:0[78]/.test(q("#veTime").textContent), `the length by the time (${q("#veTime").textContent})`);
      eq(StudioVideos.lastId, veId, "the last video opened is remembered");
      ok((await StudioVideos.list()).some(v => v.id === veId), "it's in the list");
      ok(q("#vePanel").textContent.includes("The video") && q('#vePanel [data-f="v.size"]').value === "720", "nothing selected: the video's own settings");
      ok(!q("#veMake").disabled, "Make the video is on with clips in it");
      StudioVideos.kit.change(p => { p.clips = []; });   // (Phase 5: nothing to make in an empty video)
      ok(q("#veMake").disabled && !q("#veEmpty").hidden, "and off with none");
      StudioVideos.kit.undo();
      eq(qa("#veRows .ve-clip").length, 2, "Undo brings the two clips back");
    });
    await check("Studio: 1.07 video editor: a title card added, Undo and Redo, moved, split, a join and a title", async () => {
      const V = StudioVideos.state, root = q("#studioVideos"), ids = () => V.project.clips.map(c => c.id);
      ok(StudioVideos.isOpen, "the editor is open");
      StudioVideos.kit.seek(0);
      q("#veAdd").click();
      await until(() => !q("#veDialog").hidden && q('[data-ve-tab="title"]'), "the Add box");
      q('[data-ve-tab="title"]').click();
      await until(() => q("#veTitleIn"), "the title tab");
      q("#veTitleIn").value = "Hello";
      q('[data-ve-title="card"]').click();
      await until(() => V.project.clips.length === 3, "the title card in the video");
      const card = V.project.clips[0];
      ok(card.kind === "card" && card.text === "Hello" && card.out === 4 && q("#veDialog").hidden, "a title card of 4 seconds at the red line");
      ok(V.sel?.id === card.id && q('#vePanel [data-f="c.text"]')?.value === "Hello", "the new card selected, its words in the panel");
      key("z", root, {ctrlKey: true});
      eq(V.project.clips.length, 2, "Undo took it out");
      key("y", root, {ctrlKey: true});
      eq(ids()[0], card.id, "Redo put it back");
      // moved by dragging it past the last clip
      const el = q(`#veRows [data-ve="clip:${card.id}"]`), rows = q("#veRows"), b = el.getBoundingClientRect();
      const L0 = StudioVideos.layout(V.project), endX = rows.getBoundingClientRect().left + 84 + (L0.total + 1) * V.pps;
      const pe = (type, x, target) => target.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: b.top + 10, pointerId: 1, button: 0, isPrimary: true}));
      pe("pointerdown", b.left + b.width / 2, el); pe("pointermove", b.left + b.width / 2 + 20, rows); pe("pointermove", endX, rows); pe("pointerup", endX, rows);
      eq(ids(), ["c0000001", "c0000002", card.id], "dragged to the end");
      key("z", root, {ctrlKey: true});
      eq(ids()[0], card.id, "Undo put it back first");
      key("y", root, {ctrlKey: true});
      // split at the red line: the first clip in two, the length the same
      const total = StudioVideos.layout(V.project).total;
      StudioVideos.kit.select(null);
      StudioVideos.kit.seek(1);
      key("s", root);
      eq(V.project.clips.length, 4, "Split made two clips of one");
      eq([V.project.clips[0].out, V.project.clips[1].out, V.project.clips[1].join.k], [1, 3, "cut"], "the two halves, joined by a cut");
      ok(Math.abs(StudioVideos.layout(V.project).total - total) < 1e-9, "the video's length is the same");
      // a join: through black from its square
      q('#veRows [data-ve="join:2"]').dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, cancelable: true, button: 0, pointerId: 1}));
      await until(() => !q("#veJoinPop").hidden, "the join's box");
      q('#veJoinPop [data-act="jk:black"]').click();
      eq(V.project.clips[2].join.k, "black", "the join is through black");
      key("Escape", q("#veJoinPop .chip-btn"));
      ok(q("#veJoinPop").hidden && StudioVideos.isOpen, "Esc closed the join's box, not the editor");
      // a title over the picture, its words changed in the panel
      q("#veAdd").click();
      await until(() => q('[data-ve-tab="title"]'), "the Add box");
      q('[data-ve-tab="title"]').click();
      await until(() => q('[data-ve-title="over"]'), "the title tab");
      q('#veTitleIn').value = "Hello"; q('[data-ve-title="over"]').click();   // (8.58: an empty title adds nothing)
      await until(() => V.project.titles.length === 1, "a title");
      const words = q('#vePanel [data-f="t.text"]');
      words.value = "At home"; words.dispatchEvent(new Event("input", {bubbles: true}));
      eq(V.project.titles[0].text, "At home", "the title's words from the panel");
      ok(q("#veRows .ve-title")?.textContent.includes("At home"), "and on the Titles row");
      // Space plays the video, not Scene behind it
      StudioVideos.kit.select(null);
      key(" ", root);
      ok(V.playing && !StudioScene.state.playing, "Space played the video, not the scene");
      key(" ", root);
      ok(!V.playing, "and paused it");
      // kept by the tracker as it is here
      await StudioVideos.kit.flush();
      const got = await api(`/api/studio/edit/project?id=${veId}`);
      eq(got.project.clips.map(c => c.id), ids(), "the tracker keeps the clips in the same order");
      eq(got.project.titles[0].text, "At home", "and the title");
      if (!window.StudioVideoMake) {   // (without the video maker, Make the video says so)
        q("#veMake").click();
        await until(() => q("#veMkGo"), "the Make the video box");
        q("#veMkGo").click();
        await until(() => /Couldn't make the video: the video maker didn't load\. Try again\./.test(q("#veDialog").textContent), "the message");
        key("Escape", q("#veDialog button"));
        ok(q("#veDialog").hidden, "Esc closed the box");
      }
      ok(!q("#veHelp"), "one Guide, not Help beside it (E28)");
      q("#studioVideos [data-studio-guide]").click();
      q('#studioGuide [data-studio-tour="videos"]').click();
      await until(() => !q("#veTour").hidden && q(".ve-tour-on"), "the tour, pointing at something");
      for (let i = 0; i < 6 && !q("#veTour").hidden; i++) { ok(q(".ve-tour-on"), `tour step ${i + 1} points at something`); q("#veTourNext").click(); }
      ok(q("#veTour").hidden, "the tour finished");
    });
    await check("Studio: 1.07 video editor: video files from this PC", async () => {
      if (!StudioVideos.isOpen) await StudioVideos.open({id: veId});
      ok(StudioVideos.moving({kind: "vid"}) && StudioVideos.moving({kind: "scene"}) && !StudioVideos.moving({kind: "pic"}), "a video file plays like other moving clips");
      StudioVideos.kit.addDialog("files");
      await until(() => q("#veFileIn"), "the Video files tab");
      ok(/mp4/.test(q("#veFileIn").accept) && /mov/.test(q("#veFileIn").accept), `MP4 and MOV offered (${q("#veFileIn").accept})`);
      await StudioScene.kit.veLoad();   // (as Scene loads it, with the editor)
      const vm = window.StudioVideoMake;
      eq((await vm.fileInfo(new Blob([new Uint8Array(64)]))).why, "it isn't an MP4 or MOV video", "a file that isn't a video");
      const ftyp = new Uint8Array([0, 0, 0, 16, 0x66, 0x74, 0x79, 0x70, 0x69, 0x73, 0x6f, 0x6d, 0, 0, 0, 0]);
      eq((await vm.fileInfo(new Blob([ftyp, new Uint8Array(40)]))).why, "no video could be found in it", "an MP4 with nothing in it");
      // (2053) one cut short after its details isn't taken as whole; (2052) a browser's own recording, made in pieces, has its whole length
      if (!window.StudioMp4) await new Promise((done, fail) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/mp4write.js", onload: done, onerror: () => fail(new Error("mp4write.js didn't load"))})));
      const made = window.StudioMp4.moovFor({W: 640, H: 360, fps: 30, durMs: 3000, sizes: Array(90).fill(400), keys: [1], video0: 32, avcC: Uint8Array.from([1, 66, 224, 40, 255, 225, 0, 4, 103, 66, 224, 40, 1, 0, 4, 104, 206, 60, 128]), sound: null, mdatAt: 32});
      const whole = new Uint8Array(made.mdatEnd - 32), film = "video/mp4;codecs=avc1.42E01E"; new DataView(whole.buffer).setUint32(0, whole.length); whole.set([0x6d, 0x64, 0x61, 0x74], 4);
      const full = await vm.fileInfo(new Blob([window.StudioMp4.ftyp(), whole, made.moov]));
      if (!/can't read its kind/.test(full.why)) {   // (an Edge without H.264 can't say)
        eq([full.ok, full.secs], [true, 3], "a whole video, and its length");
        ok(/cut short/.test((await vm.fileInfo(new Blob([window.StudioMp4.ftyp(), made.moov, new Uint8Array(2000)]))).why), "one cut short is said to be");
        ok(/cut short/.test((await vm.fileInfo(new Blob([window.StudioMp4.ftyp(), whole.slice(0, 9000)]))).why), "and one whose details, at the end, never came");
        if (window.MediaRecorder?.isTypeSupported(film)) {
          const cv = document.createElement("canvas"), g = cv.getContext("2d"), rec = new MediaRecorder(cv.captureStream(20), {mimeType: film}), got = []; cv.width = 320; cv.height = 240;
          rec.ondataavailable = e => got.push(e.data); const ended = new Promise(r => { rec.onstop = r; }); g.fillRect(0, 0, 320, 240); rec.start();
          for (let k = 0; k < 24; k++) { g.fillStyle = k % 2 ? "#345" : "#a46"; g.fillRect(0, 0, 320, 240); await sleep(50); }
          rec.stop(); await ended; const long = (await vm.fileInfo(new Blob(got))).secs; ok(long > 0.8, `a recording made in pieces: ${long} s of about 1.2`);
        }
      }
      key("Escape", q("#veDialog"));
      await until(() => q("#veDialog").hidden, "the Add box to close");
      for (let i = 0; i < 4 && StudioVideos.isOpen && !qa("#toast .toast.show").some(t => /again to close the video editor/.test(t.textContent)); i++) key("Escape", q("#studioVideos"));
      ok(StudioVideos.isOpen, "(8.40) Esc says what a second does");
      key("Escape", document.body); await until(() => !StudioVideos.isOpen, "the second closes the video editor");
    });
    await check("(8.35) video editor: while a video is made, its box's × waits; then Save the video…", async () => {
      if (!StudioVideos.isOpen) await StudioVideos.open({id: veId});
      const realVm = window.StudioVideoMake;
      let finish = null;
      window.StudioVideoMake = {...(realVm || {}), make: () => new Promise(r => { finish = r; })};
      const saved = [], realDl = StudioVideos.download;
      StudioVideos.download = a => saved.push(a);
      const realFetch = window.fetch, wasTab = store.get("veAddTab", "scenes");
      window.fetch = (u, ...a) => String(u) === "/api/studio/mv/list" ? Promise.resolve(new Response(JSON.stringify({videos: []}), {headers: {"Content-Type": "application/json"}})) : realFetch(u, ...a);
      try {
        StudioVideos.kit.addDialog("mv");
        await until(() => /No music videos made yet/.test(q("#veDialog").textContent), "the Music videos tab");
        ok(q('#veDialog [data-act="mvnew"]')?.textContent === "Make a music video…", "(8.37, item 30) Make a music video… there");
        ok(/In Scene, press Dance from a video and choose the song's video under A whole song\./.test(q("#veDialog").textContent), "the real buttons named: " + q("#veDialog").textContent);
        window.fetch = realFetch;
        key("Escape", q("#veDialog"));
        await until(() => q("#veDialog").hidden, "the Add box closed");
        await until(() => StudioVideos.state.project?.clips.length, "the clips");
        q("#veMake").click();
        await until(() => q("#veMkGo"), "the Make the video box");
        q("#veMkGo").click();
        await until(() => finish, "making it");
        const x = q("#veDialog [data-ve-x]");
        ok(x.getAttribute("aria-disabled") === "true" && x.title === "Stop it first", "× waits, and says why");
        finish("My video.mp4");
        await until(() => q("#veMkSave"), "made");
        ok(x.getAttribute("aria-disabled") !== "true" && !x.title, "× back once it's made");
        eq(saved.map(l => l.download), ["My video.mp4"], "(8.37, item 36) saved as soon as it's made");
        ok(/Made and saved My video\.mp4 in Windows' Downloads folder\./.test(q("#veDialog").textContent), "and says so");
        eq(q("#veMkSave").textContent, "Save another copy…", "not \"to your Downloads folder\": it goes in Windows' Downloads folder");
      } finally {
        window.fetch = realFetch; store.set("veAddTab", wasTab);
        if (finish) finish(null);
        window.StudioVideoMake = realVm; StudioVideos.download = realDl;
        await until(() => !StudioVideos.state.job, "the job over");
        if (!q("#veDialog").hidden) key("Escape", q("#veDialog"));
      }
      await until(() => q("#veDialog").hidden, "the box closed");
    });
    await check("Studio: Phase 5, P3: title cards from the Timeline, a card per event, and a legacy's heirs", async () => {
      if (!StudioVideos.isOpen) await StudioVideos.open({id: veId});
      const K = StudioVideos.kit, V = StudioVideos.state, A = sim("Arthur").guid, C = sim("Clara").guid;
      const day = (d, h = 12) => Date.UTC(2026, 0, d, h) / 1000;
      const rows = [
        {subject: C, stamp: day(3), field: "age", old: "Toddler", new: "Child"},
        {subject: A, stamp: day(1), field: "partner", old: "", new: "Beatrice Roseland (Married)"},
        {subject: A, stamp: day(2), field: "level", old: "2", new: "3"},
        {subject: A, stamp: day(2), field: "funds", old: "1", new: "2"},
        {subject: A, stamp: day(4), field: "partner", old: "", new: "Tina Townie (Engaged)"},
        {subject: C, stamp: day(5), field: "new", old: "", new: "", baby: true},
        {subject: A, stamp: day(6), field: "dead", old: "No", new: "Yes"},
        {subject: "0000ffff", stamp: day(6), field: "dead", old: "No", new: "Yes"}];
      const first = new Map([[A, "Arthur"], [C, "Clara"]]), nameOf = g => first.get(g) || "";
      eq(K.timelineCards(rows, nameOf).map(c => [c.text, c.text2]), [["Arthur married Beatrice", ""], ["Arthur was promoted", "Level 3"], ["Clara grew up", "Now a child"],
        ["Arthur got engaged to Tina", ""], ["Clara was born", ""], ["Arthur died", ""]], "a card per event, oldest first, nobody unknown");
      eq(K.timelineCards(rows, nameOf, day(2, 0), day(3, 23)).map(c => c.text), ["Arthur was promoted", "Clara grew up"], "only the stretch of time asked for");
      // a legacy: one card per heir, the founder first
      const prefs = data.prefs, was = prefs?.legacy_founder;
      if (!was) eq(K.legacyCards(), [], "no founder, no legacy cards");
      data.prefs = {...(prefs || {}), legacy_founder: sim("Old").guid};
      try { eq(K.legacyCards()[0], {text: "Generation 1: Old Roseland", text2: "The founder"}, "the founder's card"); }
      finally { data.prefs = prefs; }
      // the Add box's own tab: whose story, a stretch of time, the cards listed, then added at the red line
      const realFetch = window.fetch, asked = [];
      window.fetch = (u, ...a) => { const p = String(u); if (/\/api\/hood\/[^/]+\/history\?/.test(p)) { asked.push(p); return Promise.resolve(new Response(JSON.stringify({changes: rows.filter(r => r.subject === A)}), {headers: {"Content-Type": "application/json"}})); } return realFetch(u, ...a); };
      try {
        K.seek(0);
        const n0 = V.project.clips.length;
        K.addDialog("timeline");
        await until(() => q("#veTlWho"), "From the Timeline");
        eq(q('[data-ve-tab="timeline"]').textContent, "From the Timeline", "the tab's name");
        const who = q("#veTlWho"); who.value = A; who.dispatchEvent(new Event("change"));
        await until(() => /Arthur died/.test(q("#veTlList").textContent), "Arthur's cards listed").catch(e => { throw new Error(e.message + ": " + q("#veTlList")?.textContent + " | " + asked.join(" ")); });
        ok(asked.some(p => p.includes("subject=" + A)), "Arthur's Timeline asked for: " + asked.join(" "));
        eq(q("#veTlGo").textContent, "Add 4 title cards", "the button says how many");
        q("#veTlGo").click();
        await until(() => V.project.clips.length === n0 + 4, "four cards in the video");
        const added = V.project.clips.slice(0, 4);
        eq(added.map(c => [c.kind, c.text, c.out]), [["card", "Arthur married Beatrice", 4], ["card", "Arthur was promoted", 4], ["card", "Arthur got engaged to Tina", 4], ["card", "Arthur died", 4]], "each a title card of 4 seconds, in order");
        key("z", q("#studioVideos"), {ctrlKey: true});
        eq(V.project.clips.length, n0, "one Undo takes them all out");
      } finally { window.fetch = realFetch; if (!q("#veDialog").hidden) key("Escape", q("#veDialog")); }
    });
    await check("Studio: phase 3.4: Add to my video from a 3D view outside Scene", async () => {
      await StudioScene.kit.veLoad();
      const vm = window.StudioVideoMake, cv = Object.assign(document.createElement("canvas"), {width: 264, height: 320}), g = cv.getContext("2d");
      let shade = 0, on = true;
      const tick = () => { if (!on) return; g.fillStyle = `rgb(${shade = (shade + 9) % 255},80,120)`; g.fillRect(0, 0, 264, 320); requestAnimationFrame(tick); };
      tick();
      try {
        const still = await vm.addFromCanvas({canvas: cv, secs: 0, hold: 3, id: veId, name: "A face"});
        eq(still.id, veId, "into the video asked for");
        let P = (await api(`/api/studio/edit/project?id=${veId}`)).project, c = P.clips.at(-1);
        eq([c.kind, c.out, c.name], ["pic", 3, "A face"], "a still picture, held 3 seconds, at the end");
        if (typeof VideoEncoder !== "undefined" && await window.StudioMp4.h264(1920, 1080, 30)) {
          await vm.addFromCanvas({canvas: cv, secs: 0.5, id: veId, name: "Moving"});
          P = (await api(`/api/studio/edit/project?id=${veId}`)).project; c = P.clips.at(-1);
          eq([c.kind, c.len, c.sound], ["vid", 0.5, false], "half a second of the moving view, as a video clip");
          ok(performance.now !== undefined && !Object.prototype.hasOwnProperty.call(performance, "now"), "the page's own clock is back");
          // (Phase 5) two clips cut from one file: the file is read once when making the video
          const two = {...P, size: "720", clips: [{...c, id: "ca", out: 0.25}, {...c, id: "cb", in: 0.25}], titles: [], sounds: []};
          const realFetch = window.fetch, media = [];
          window.fetch = (u, ...a) => { if (/\/api\/studio\/edit\/media\?/.test(String(u))) media.push(String(u)); return realFetch(u, ...a); };
          try { await vm.make({id: veId, project: two, size: "720", name: "Check", job: {off: false}, say: () => {}}); }
          finally { window.fetch = realFetch; }
          eq(media.length, 1, "the clip's file was fetched once for both clips");
        }
      } finally { on = false; }
    });
    await check("8.37 video editor editing: snapping, titles with their clip, several at once, [ and ], zoom, short clips and Split's name", async () => {
      if (!StudioVideos.isOpen) await StudioVideos.open({id: veId});
      const V = StudioVideos.state, K = StudioVideos.kit, root = q("#studioVideos"), cut = {k: "cut", d: 0.5};
      const title = (id, at) => ({id, at, dur: 1, text: "Over " + id, text2: "", style: "low", font: "plain", colour: "white", fade: true});
      K.change(p => { p.clips = [veCard("e0000001", "pink", 4, cut), veCard("e0000002", "blue", 4, cut)]; p.titles = [title("t0000001", 5)]; p.sounds = []; });
      K.select(null); K.seek(0);
      eq(q("#veSplit").textContent, "Split", "with the red line at the start, Split has nothing to name");
      K.seek(5);
      eq(q("#veSplit").textContent, "Split “Card blue” at 0:05.0", "Split names the clip it will cut, and where");
      // (titles stay with the clip under them: the first clip one second shorter, the title over the blue one a second earlier)
      K.select("clip", "e0000001");
      K.seek(3); key("]", root);
      eq([V.project.clips[0].out, V.project.titles[0].at], [3, 4], "] ends the clip at the red line, and the blue clip's title moves with it");
      key("z", root, {ctrlKey: true});
      eq(V.project.titles[0].at, 5, "Undo puts both back");
      K.seek(1); key("[", root);
      eq([V.project.clips[0].out, V.project.titles[0].at, V.t], [3, 4, 0], "[ starts the picture at the red line; the red line goes to its new start");
      // (reordered: the title goes with its clip to the front)
      K.change(p => { const [c] = p.clips.splice(1, 1); p.clips.unshift(c); });
      eq(V.project.titles[0].at, 1, "the blue clip moved first, its title with it");
      key("z", root, {ctrlKey: true}); key("z", root, {ctrlKey: true});
      eq([V.project.clips[0].out, V.project.titles[0].at], [4, 5], "two Undos, as it was");
      // (a title moved itself is left where it's put)
      K.change(p => { p.titles[0].at = 2; });
      eq(V.project.titles[0].at, 2, "a title moved by hand stays where it's put");
      key("z", root, {ctrlKey: true});
      // (snapping: a time within 8 pixels of the red line goes onto it; Alt leaves it)
      K.seek(6);
      const near = 6 + 4 / V.pps;
      eq(K.snapBy([near], "", {altKey: false})?.at, 6, "onto the red line");
      eq(K.snapBy([near], "", {altKey: true}), null, "Alt places it freely");
      eq(K.snapBy([4 + 3 / V.pps], "", {})?.at, 4, "onto a clip's end");
      // (a title dragged near the red line lands on it)
      K.select(null); K.seek(7);
      const el = q('#veRows [data-ve="title:t0000001"]'), rows = q("#veRows"), b = el.getBoundingClientRect();
      const pe = (type, x, target, more = {}) => target.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: b.top + 10, pointerId: 1, button: 0, isPrimary: true, ...more}));
      const x0 = b.left + b.width / 2, dx = (2 - 3 / V.pps) * V.pps;   // (two seconds less three pixels: onto 7)
      pe("pointerdown", x0, el); pe("pointermove", x0 + 20, rows); pe("pointermove", x0 + dx, rows);
      ok(q("#veSnapLine"), "a line shows where it snapped");
      pe("pointerup", x0 + dx, rows);
      eq([V.project.titles[0].at, !!q("#veSnapLine")], [7, false], "the title starts on the red line, and the line goes");
      key("z", root, {ctrlKey: true});
      // (Shift-click: two at once, removed together, one Undo)
      q('#veRows [data-ve="clip:e0000001"]').focus();   // (the keyboard on the first clip selects it)
      eq(V.sel, {k: "clip", id: "e0000001"}, "the first clip selected");
      const cl = q('#veRows [data-ve="clip:e0000002"]');
      cl.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true, cancelable: true, button: 0, pointerId: 1, shiftKey: true, clientX: cl.getBoundingClientRect().left + 30, clientY: cl.getBoundingClientRect().top + 10}));
      eq(qa("#veRows .ve-clip.sel").length, 2, "Shift-click selects a second clip");
      ok(/2 selected/.test(q("#vePanel").textContent), "the panel says how many");
      key("Delete", root);
      eq(V.project.clips.length, 0, "Delete takes both");
      key("z", root, {ctrlKey: true});
      eq(V.project.clips.length, 2, "one Undo brings both back");
      // (zoom: Ctrl+wheel, and Whole video)
      const pps = V.pps;
      q("#veScroll").dispatchEvent(new WheelEvent("wheel", {bubbles: true, cancelable: true, ctrlKey: true, deltaY: -100, clientX: rows.getBoundingClientRect().left + 200}));
      ok(V.pps > pps, "Ctrl+wheel zooms in");
      q("#veWhole").click();
      ok(84 + StudioVideos.layout(V.project).total * V.pps <= q("#veScroll").clientWidth, "Whole video fits it all in view");
      // (a very short clip has no handles, so it can be moved)
      K.change(p => { p.clips[0].out = 0.5; });
      K.wholeVideo(); V.pps = 20; StudioVideos.kit.select(null);
      StudioVideos.kit.zoomTo(20, 0);
      eq(q('#veRows [data-ve="clip:e0000001"] .ve-edge'), null, "a clip under 24 pixels wide has no handles");
      ok(q('#veRows [data-ve="clip:e0000002"] .ve-edge'), "a longer one has");
      key("z", root, {ctrlKey: true});
    });
    await check("Studio: 1.07 video editor closes cleanly back to Scene", async () => {
      if (!StudioVideos.isOpen) await StudioVideos.open({id: veId});
      q('#studioVideos [data-act="close"]').click();
      await until(() => !StudioVideos.isOpen, "the editor to close");
      ok(sceneOpen() && document.activeElement === q("#scCv"), "back in Scene, on its picture");
      ok(qa("#veMedia video, #veMedia audio").every(m => m.paused), "nothing still playing");
      await api("/api/studio/edit/delete", {id: veId});
      ok(!(await StudioVideos.list()).some(v => v.id === veId), "the check's video deleted");
      await closeScene();
      ok(!StudioVideos.isOpen, "closing Scene leaves the editor closed");
    });
    await check("(8.40) Make for the game: a second Esc closes it, and never Scene behind it", async () => {
      await Studio.scene({}); await until(() => sceneOpen() && q("#scClose"), "Scene");
      if (window.StudioMaker?.open) await StudioMaker.open({}); else q("#makerBtn").click();
      await until(() => q("#studioMaker"), "Make for the game");
      key("Escape", document.body); ok(q("#studioMaker") && sceneOpen(), "the first closes nothing");
      key("Escape", document.body); await until(() => !q("#studioMaker"), "the second closes Make for the game");
      ok(sceneOpen(), "Scene stays open behind it");
      await closeScene();
    });
    await check("8.37 Videos opens the editor at once, with Scene quietly behind it", async () => {
      const r = await api("/api/studio/edit/save", {project: {v: 1, name: "Opens at once", join: {k: "cut", d: 0.5}, start: "fade", end: "fade", size: "720", clips: [veCard("f0000001", "pink", 4)], titles: [], sounds: []}});
      const opening = Studio.scene({videos: r.id});
      await until(() => StudioVideos.isOpen && q("#studioVideos .sc-close"), "the editor, with its Close, before Scene is ready");
      await opening;
      await until(() => q("#studioScene #studioVideos"), "the editor inside Scene once Scene is open");
      ok(!/Your last scene/.test(q("#toast")?.textContent || ""), "Scene's last-scene message isn't shown over the editor");
      ok(document.activeElement === q("#studioVideos") || q("#studioVideos").contains(document.activeElement), "the keyboard is in the editor");
      ok(/· (kept|keeping…|changed)$/.test(q("#veState").textContent), "the top bar says the video is kept: " + q("#veState").textContent);
      q('#studioVideos [data-act="close"]').click();
      await until(() => !StudioVideos.isOpen, "the editor closed");
      await closeScene();
      await api("/api/studio/edit/delete", {id: r.id});
    });
    await check("8.38: a chosen Sim's own clothes in Make for the game, the chosen lot in the Lot maker, and a photo Sim's partner and children", async () => {
      const real = window.api, able = data.sims.filter(s => s.playable && !s.dead && s.age === "Adult"), me = able[0], asked = [], faces = [], realView = window.f3dView;
      let drawn = 0, shut = 0;
      const worn = [{kind: "hair", key: "0000000a:0000000b", label: "Bob, red", when: "Everyday", what: "hair", file: ""},
                    {kind: "clothes", key: "0000000c:0000000d", label: "Suit <b>, blue", when: "Formal", what: "outfit", file: ""}];
      window.api = async (path, body) => {
        if (path.startsWith("/api/face3d/status")) return {state: "ready"};
        if (path.startsWith("/api/studio/make/worn.json")) { asked.push(path); return {worn}; }
        if (path.startsWith("/api/studio/make/card.json")) return {png: ""};
        if (path === "/api/studio/make/plan") { asked.push(body); return {error: "Not this time."}; }
        if (path.startsWith("/api/studio/photo/face.json")) { const id = new URLSearchParams(path.split("?")[1]).get("id"); faces.push(id[0]); return id[0] === "b" ? {error: "Not this one."} : {face: {}}; }
        if (path === "/api/studio/photosims") return {sims: [{id: "a".repeat(16), name: "Rosa <b>", sex: "f", age: "Adult", hair: "red"}, {id: "b".repeat(16), name: "Tom", sex: "m", age: "Child", hair: "red"}]};
        return real(path, body);
      };
      try {
        openPanel({kind: "sim", guid: me.guid, tab: "overview"}); await sleep(100);
        q("#makerBtn").click();
        await until(() => qa("[data-mk-worn]").length === 2, "what they wear");
        ok(asked[0].endsWith("guid=" + me.guid), "whose clothes were asked for: " + asked[0]);
        ok(/^What .+ wears$/.test(q("#mkWorn h3").textContent) && !q("#mkWorn b b"), "its heading and names");
        q('[data-mk-worn="1"]').click();
        await until(() => asked.length > 1, "the outfit to start from");
        eq([asked[1].kind, asked[1].key], ["clothes", worn[1].key], "started from the outfit clicked");
        await StudioMaker.close(); closePanel(true);
        q("#makerBtn").click(); await until(() => q("#mkMade"), "Make for the game with nobody chosen");
        ok(!q("#mkWorn"), "nobody chosen, nobody's clothes"); await StudioMaker.close();
        // the Lot maker: the lot at the top, and not on a plain open
        await StudioLots.open({lot: {id: 3, name: "Quiet <b> Lot"}});
        ok(q("#lmChosen h3").textContent === "Quiet <b> Lot" && q("#lmFocusCheck") && q("#lmFocusHist"), "the chosen lot's own buttons");
        await StudioLots.close(); await StudioLots.open({});
        ok(!q("#lmChosen"), "a plain open has no chosen lot"); await StudioLots.close();
        // Photo Sims
        let go; const gate = new Promise(r => go = r);
        window.f3dView = () => { drawn++; return {loaded: gate, close() { shut++; }}; };
        openPanel({kind: "photos"}); await until(() => qa(".ph-row").length === 2, "the photo Sims");
        eq(qa(".ph-row .ph-face").map(e => e.textContent), ["R", "T"], "an initial until a face is drawn");
        go();
        await until(() => faces.length === 2 && q("img.ph-face"), "their faces");
        eq([drawn, shut, qa("img.ph-face").length, q("span.ph-face").textContent], [1, 1, 1, "T"], "one drawn and let go, and the one that can't be keeps its initial");
        await until(() => q("#phWait").hidden, "nothing said about waiting once they're drawn (1826)");
        eq(qa(".ph-row")[0].querySelectorAll(".ph-acts > .btn").length, 2, "two buttons on a row");
        eq([...qa(".ph-row")[0].querySelectorAll(".menu-item")].map(b => b.firstChild.textContent), ["Put in the game…", "Share…", "Find a partner", "See their children"], "the rest under ⋯");
        {   // on the lowest row in sight, the menu is brought into view
          const list = q("#dBody"), row = qa(".ph-row").at(-1), m = row.querySelector("details.menu"); list.style.paddingTop = Math.max(0, list.getBoundingClientRect().bottom - row.getBoundingClientRect().bottom - 4) + "px";
          m.querySelector("summary").click(); await sleep(80); const p = m.querySelector(".menu-panel").getBoundingClientRect(), b = list.getBoundingClientRect();
          ok(p.height > 50 && p.bottom <= b.bottom + 1, "its ⋯ menu falls below the list: " + p.bottom + " of " + b.bottom); m.open = false; list.style.paddingTop = ""; list.scrollTop = 0;
        }
        eq([qa("[data-ph-partner]").length, qa("[data-ph-kids]").length], [1, 1], "partner and children for the adult, not the child");
        q("[data-ph-partner]").click(); await until(() => q("[data-ph-all]"), "Find a partner");
        ok(q("#dName").textContent === "A partner for Rosa <b>", q("#dName").textContent);
        const row = q("[data-ph-with]");
        if (row) {
          const g = row.dataset.phWith, o = simsByGuid().get(g);
          ok(canDate(o) && !isTaken(o) && o.age !== "Teen", "a taken Sim or a teen is offered to an adult");
          row.click(); await until(() => panel?.kind === "baby", "Babies");
          eq([panel.pa, panel.b], ["a".repeat(16), g], "both parents in Babies");
        }
        openPanel({kind: "photos"}); await until(() => q("[data-ph-kids]"), "the photo Sims again");
        eq([qa("img.ph-face").length, drawn], [1, 1], "a face drawn once is kept");
        q("[data-ph-kids]").click(); await until(() => panel?.kind === "baby", "Babies from See their children");
        eq(panel.pa, "a".repeat(16), "the photo Sim is a parent");
      } finally { window.api = real; window.f3dView = realView; closePanel(true); }
    });
    await check("(Phase 5, P18) a made item waiting is on Today with Put in the game: Make for the game's question first", async () => {
      const real = window.api, realAsk = window.ask, put = [];
      const item = {id: "a1b2c3d4", from: "Anna's things", added: 1, recipe: {kind: "hair", name: "Sky", what: "Long hair in sky blue"}};
      window.api = async (path, body) => {
        if (path === "/api/studio/share/made/put") { put.push(body); return {file: "Sims 2 Tracker sky.package"}; }
        if (path === "/api/studio/share/made") return {items: [put.length ? {...item, done: "Sims 2 Tracker sky.package"} : item]};
        return real(path, body);
      };
      let asked = null, answer = false;
      window.ask = async o => { asked = o; return answer; };
      const hidden = store.get("todayHidden", []);
      try {
        store.set("todayHidden", []);
        openPanel({kind: "today"});
        await until(() => q('#todaySince [data-since-put="a1b2c3d4"]'), "the waiting item on Today");
        ok(/Waiting to go in the game: Long hair in sky blue from “Anna's things”/.test(q("#todaySince").textContent), "its words: " + q("#todaySince").textContent);
        q('[data-since-put="a1b2c3d4"]').click();
        await until(() => asked, "Make for the game's question");
        ok(asked.title === "Put it in the game" && /must be closed/.test(asked.html) && asked.ok === "Put it in the game", "not Make for the game's own question");
        await sleep(100);
        eq(put, [], "it went in after a no");
        ok(!q('[data-since-put="a1b2c3d4"]').disabled, "the button stays off after a no");
        answer = true; asked = null;
        q('[data-since-put="a1b2c3d4"]').click();
        await until(() => put.length, "Put in the game");
        eq(put[0], {id: "a1b2c3d4", hood: current}, "what was put in");
        await until(() => !q("[data-since-put]"), "the list again, without it");
        ok(/Put in the game as “Sims 2 Tracker sky\.package”\. Undo is in Tracker's changes\./.test(q("#toast").textContent), "no word on where Undo is: " + q("#toast").textContent);
        // Arrange: hidden, the part isn't drawn
        put.length = 0;
        store.set("todayHidden", ["since"]); renderPanel(); await sleep(200);
        ok(!q("#todaySince") && !q("[data-since-put]"), "Since you last played shows while hidden");
      } finally { window.api = real; window.ask = realAsk; store.set("todayHidden", hidden); }
      closePanel(true);
    });
    await check("audit of 8.47, item 5: closing the tracker names Studio's unsaved work, keeps the rest first, and a window's X asks too", async () => {
      const LV = window.StudioLeaving, real = window.api, realAsk = window.ask, realGone = window.replacePage, sent = [], asked = [];
      let answer = null, other = null, otherSays = [], closed = 0;
      const leave = () => { const e = new Event("beforeunload", {cancelable: true}); dispatchEvent(e); return e.defaultPrevented; };
      ok(LV, "leaving.js didn't load");
      try {
        window.api = async (p, b) => { if (p === "/api/quit") { sent.push("quit"); return {ok: true}; } if (/autosave$/.test(p) && b?.scene) sent.push("scene"); return real(p, b); };
        window.ask = async o => { asked.push(o); return answer; };
        window.replacePage = () => {}; window.close = () => {};   // (never put back: the page closes itself 1.5 s after "Tracker stopped", which shut the whole test window)
        const guid = data.sims.find(s => !s.dead && !s.gone && !s.species).guid;
        await Studio.scene({guids: [guid]}); await until(() => sceneOpen() && StudioScene.state.scene?.sims.length === 1, "a scene");
        await LV.keep();
        eq([LV.unsaved(), leave()], [[], false], "a scene alone keeps itself, so nothing is asked");
        // a photo Sim not saved yet
        StudioScene.photoDialog({name: "Rana", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black"});
        await until(() => q("#scPhSteps"), "the photo Sim window");
        eq(LV.unsaved(), ["A new Sim that hasn't been saved yet"], "the photo Sim is named");
        ok(leave(), "the window's X closes over an unsaved photo Sim");
        await quitTracker();
        ok(asked.length === 1 && /unsaved work in Studio/.test(asked[0].title) && /new Sim that hasn(&#39;|')t been saved/.test(asked[0].html) && asked[0].no === "Keep working", "closing the tracker doesn't name it: " + JSON.stringify(asked));
        ok(!sent.includes("quit") && q("#scPhSteps") && !trackerClosed, "Keep working closed something");
        StudioScene.closeDialog();
        // the same in Studio's own window (another page of this tracker), which keeps its work before the tracker stops
        other = new BroadcastChannel("studio-leaving");
        otherSays = ["The story page's 2 shots"];
        other.onmessage = e => { const m = e.data; if (!m.ask) return; if (m.ask === "keep") sent.push("other kept"); if (m.ask === "close") closed++;
          other.postMessage({answer: m.id, from: "other", list: m.ask === "unsaved" ? otherSays : []}); };
        asked.length = sent.length = 0;
        await quitTracker();
        ok(asked.length === 1 && /The story page(&#39;|')s 2 shots/.test(asked[0].html) && !sent.includes("quit"), "the other window's work isn't named");
        otherSays = []; asked.length = 0; answer = true;
        StudioScene.state.lastAuto = "";   // (changed since its last copy)
        await quitTracker();
        ok(asked.length === 1 && asked[0].title === "Close Sims 2 Tracker?", "nothing unsaved: the usual question");
        ok(sent.includes("scene") && sent.includes("other kept") && sent.indexOf("quit") === sent.length - 1, "the work isn't kept before the tracker stops: " + sent);
        eq(closed, 1, "the other window was told to close");
      } finally {
        window.api = real; window.ask = realAsk; window.replacePage = realGone; trackerClosed = false; other?.close();
        if (q("#scDialog") && !q("#scDialog").hidden) StudioScene.closeDialog();
        await closeScene();
      }
    });
    await check("audit of 8.47, item 6: a request over 4 MB is sent in pieces, and one that's too big says so", async () => {
      const real = window.fetch, sent = [];
      window.fetch = (u, o) => { if (/\/api\/studio\/(pieces|lots|scene)/.test(u)) sent.push([u, o?.body?.length || 0]); return real(u, o); };
      try {
        const got = await api("/api/studio/lots/planread", {picture: btoa("%PDF" + "x".repeat(4_500_002))});
        ok(/isn't a picture/.test(got.error || ""), "the plan didn't reach its reader: " + JSON.stringify(got).slice(0, 200));
        ok(sent.length > 2 && sent.every(([u, n]) => u === "/api/studio/pieces" && n < 4e6), "not in pieces under 4 MB: " + JSON.stringify(sent));
        let why = "";
        try { await api("/api/studio/lots/scan", {file: "A".repeat(15e6)}); } catch (e) { why = couldnt("use the room scan", e); }
        eq(why, "Couldn't use the room scan: it's too big to send. Try again.", "too big, in plain words");
      } finally { window.fetch = real; }
    });
    await check("plan 302: a scene started without opening the last one never takes its place", async () => {
      const S = StudioScene.state, was = [S.scene, S.id], other = hoods.find(h => h.id !== current).id, api0 = window.api;
      const made = await api("/api/studio/photosim", {sim: {name: "Ines", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "black"}});
      const spec = (await api("/api/studio/photosims")).sims.find(x => x.id === made.id), ids = [made.id];
      const body = (name, hood) => ({...StudioScene.blank(), hood, name, sims: [{guid: sim("Arthur").guid, name: "Arthur", place: {x: 0, y: 0, z: 0, turn: 0}}]});
      const last = async () => (await api("/api/studio/autosave")).scene?.name || "", aside = async () => (await api("/api/studio/unsaved")).scenes.map(x => x.scene.name);
      const fresh = async name => { await closeScene(); S.scene = null; S.id = ""; S.keepLast = false; await api("/api/studio/autosave", {scene: body(name, name === "Theirs" ? other : current)}); };
      try {
        // only the photo window open: a new Sim saved in it starts no scene
        await fresh("Mine");
        await Studio.scene({maker: "photo"});
        await until(() => q("#scDialog") && !q("#scDialog").hidden, "the photo window");
        const {id, ...unsaved} = spec;
        StudioScene.photoDialog({...unsaved, name: "Ines two"});
        await until(() => q("#scPhSave") && !q("#scPhSave").closest("[inert]"), "its Save");
        q("#scPhSave").click();
        await until(() => qa("#toast .toast").some(t => /^Saved/.test(t.textContent)) || S.scene.sims.length, "saved");
        ids.push(...(await api("/api/studio/photosims")).sims.filter(x => x.name === "Ines two").map(x => x.id));
        eq([ids.length, S.scene.sims.length], [2, 0], "the Sim is kept, and no scene started");
        await StudioScene.keepNow();
        eq(await last(), "Mine", "the last scene");
        // added to a scene there: the last one goes with the unsaved scenes, once
        qa("#toast .toast-act").find(b => b.textContent === "Add to a new scene").click();
        await until(() => S.scene.sims.length === 1, "the Sim in the scene");
        await StudioScene.keepNow();
        ok(await last() !== "Mine" && (await aside())[0] === "Mine", "the last scene was written over: " + await aside());
        // the last scene is another neighbourhood's
        await fresh("Theirs");
        await Studio.scene({}); await until(() => sceneOpen(), "Scene");
        await StudioScene.addSims([sim("Beatrice").guid]);
        await StudioScene.keepNow();
        ok(await last() !== "Theirs" && (await aside())[0] === "Theirs", "another neighbourhood's scene was written over: " + await aside());
        // when it can't be put there, it isn't written over
        await fresh("Third");
        window.api = async (p, b) => { if (p === "/api/studio/autosave" && b?.scene && b.aside) throw new Error("no room"); if (p === "/api/studio/autosave" && !b) throw new Error("busy"); return api0(p, b); };
        await Studio.scene({guids: [sim("Beatrice").guid]}); await until(() => sceneOpen() && S.scene.sims.length, "Scene");
        await StudioScene.keepNow();
        window.api = api0;
        eq(await last(), "Third", "the last scene that couldn't be read");
      } finally {
        window.api = api0;
        q("#scDialog [data-sc-dlg-close]")?.click(); q("#scPhLeaveGo")?.click();
        await closeScene();
        for (const x of ids) await api("/api/studio/photosim/delete", {id: x});
        await api("/api/studio/autosave", {clear: true}); S.keepLast = false;
        [S.scene, S.id] = was;
      }
    });
    await check("plan 301: a sound and a picture that fit in one request are taken, whatever their size", async () => {
      const text = n => { let s = ""; for (let i = 0; i < n; i++) s += "xyz123"[i % 6]; return s; };
      const wav = "RIFF" + text(4) + "WAVE" + text(2_890_000), jpg = "\xff\xd8\xff" + text(2_790_000) + "\xff\xd9";
      const s = await api("/api/studio/mysound", {data: btoa(wav), name: "A long sound"});
      ok(!s.error && s.id, "the sound was refused: " + JSON.stringify(s));
      const p = await api("/api/studio/picture", {data: btoa(jpg)});
      ok(!p.error && p.id, "the picture was refused: " + JSON.stringify(p));
      // letters outside plain English take more bytes than characters: still judged by what's sent
      const real = window.fetch, sent = [];
      window.fetch = (u, o) => { if (String(u).startsWith("/api/studio/")) sent.push(u); return real(u, o); };
      try { await api("/api/studio/lots/planread", {picture: "\u20ac".repeat(1_400_000)}).catch(() => {}); } finally { window.fetch = real; }
      ok(sent.length > 1 && sent.every(u => u === "/api/studio/pieces"), "over 4 MB in bytes wasn't sent in pieces: " + sent);
    });
    await check("audit of 8.47, items 46 to 50: a photo Sim alone, the list read again, Tab kept in, models off the page, one 3D message", async () => {
      const real = window.api, box = document.createElement("div"), back = document.createElement("button");
      let list = 0;
      try {
        // Tab goes round a window's own controls
        box.innerHTML = `<button id="tA">a</button><button disabled>x</button><input id="tB"><div hidden><button>h</button></div><details><summary id="tC">s</summary><button>in a closed fold</button></details>`;
        document.body.append(box, back);
        const tab = (shift = false) => { const e = new KeyboardEvent("keydown", {key: "Tab", shiftKey: shift, bubbles: true, cancelable: true}); Studio.trapTab(box, e); ok(e.defaultPrevented, "Tab left to the browser"); return document.activeElement.id; };
        q("#tA").focus();
        eq([tab(), tab(), tab(), tab(true), tab(true)], ["tB", "tC", "tA", "tC", "tB"], "the way round");
        // Photo Sims read again when Studio's window may have changed them
        window.api = async (p, b) => { if (p === "/api/studio/photosims") { list++; return {sims: []}; } return real(p, b); };
        openPanel({kind: "photos"});
        await until(() => list === 1 && /haven.t made any Sims yet/.test(q("#dBody").textContent), "Photo Sims");
        dispatchEvent(new Event("focus"));
        await until(() => list === 2, "the list read again on coming back");
        const other = new BroadcastChannel("studio-photos"); other.postMessage(1); await until(() => list === 3, "and as soon as another window changes them (1408)"); other.close();
        closePanel(true);
        // a photo Sim's window on its own: the last scene isn't read first, and is still there for Scene
        const last = StudioScene.state.scene, was = StudioScene.state.id, asks = [];
        StudioScene.state.scene = null;
        window.api = async (p, b) => { asks.push(p + (b?.clear ? " clear" : "")); return p === "/api/studio/photosims" ? {sims: []} : real(p, b); };
        await Studio.scene({maker: "photo"});
        await until(() => q("#scDialog") && !q("#scDialog").hidden, "the photo window");
        ok(!asks.includes("/api/studio/autosave"), "the last scene was read first: " + asks);
        ok(StudioScene.state.onlyMaker && !StudioScene.state.scene.sims.length, "an empty scene behind it");
        q("#scDialog [data-sc-dlg-close]").click();
        await sleep(100);
        ok(!asks.includes("/api/studio/autosave clear"), "the last scene's copy was cleared");
        await closeScene();
        asks.length = 0;
        await Studio.scene({});
        ok(asks.includes("/api/studio/autosave") && !StudioScene.state.onlyMaker, "Scene itself doesn't bring the last scene back");
        await closeScene();
        StudioScene.state.scene = last; StudioScene.state.id = was;
        // a model answers from its worker as it does on the page
        const Real = window.Worker;
        const warned = [], warn = console.warn; console.warn = (...a) => warned.push(a.join(" ")); const err = console.error;
        console.error = (...a) => { if (!/onnxruntime/.test(a[0])) err(...a); };   // (the library's own notes about the model)
        try {
          const name = "/studio/lib/face_recognition_sface_2021dec_int8.onnx", x = () => Float32Array.from({length: 3 * 112 * 112}, (_, i) => (i * 37) % 256);
          const off = await StudioScene.kit.ortModel(name), a = await off.run(x(), [1, 3, 112, 112]);
          eq(warned.length, 0, "the worker didn't start: " + warned);
          window.Worker = class { constructor() { throw new Error("no workers"); } };
          const on = await StudioScene.kit.ortModel(name), b = await on.run(x(), [1, 3, 112, 112]);
          ok(warned.length === 1 && a.length === 128 && a.every((v, i) => v === b[i]), "the worker's answer isn't the page's");
        } finally { window.Worker = Real; console.warn = warn; console.error = err; }
        ok(/^Couldn't draw in 3D: .*graphics acceleration/.test(Studio.no3d()), "what to try when 3D can't be drawn");
      } finally { window.api = real; box.remove(); back.remove(); closePanel(true); await closeScene(); }
    });
    const rest = errors.splice(0);
    await fetch("/__page_checks", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({checks, errors: rest})});
  }
  addEventListener("load", () => setTimeout(() => run().catch(e => fetch("/__page_checks", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({checks, errors: ["the checks themselves failed: " + ((e && e.stack) || e)]})})), 50));
})();
