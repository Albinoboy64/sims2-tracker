/* Sims 2 Tracker Studio, stage 1: the part loaded in every Studio build (studio/studio_server.py serves it).
   index.html loads it only when the tracker says Studio is switched on (studioBoot). Faces and Babies are the
   tracker's own panels (its side bar's Studio group, since Part 7); this adds Studio's own parts from the outside:
   - the side bar: Scene (D) in the Studio group, after Faces and Babies;
   - Pose in Scene on Faces, on Babies' children in 3D, on a Sim's page and on a household page;
   - Babies: photo Sims as parents, and the neighbourhood list beside the heading of both.
   Scene, the full-window part, is in scene.js, loaded only when it's opened. */
"use strict";
(() => {
  if (window.Studio) return;
  const Studio = window.Studio = {version: ""};
  // Buy and Build mode's groups, each in its colour, in the Lot maker's plan and lists, Make for the game and Scene (E13)
  Studio.THING_COLOURS = {Comfort: "#8a6d4a", Surfaces: "#b98a4e", Appliances: "#6f7f8c", Electronics: "#46566e", Plumbing: "#4f97a3", Lighting: "#c9a227",
                          Decorative: "#9a5f7a", Garden: "#3f6b3a", Hobbies: "#7a5aa0", Miscellaneous: "#77706a", "Made by you": "#b0553a",
                          Windows: "#7ba7c9", "Doors and arches": "#a0643c", Columns: "#a59c88", Curtains: "#b56576", Other: "#8c8c8c"};
  // ---- Undo: every Studio tool that keeps a list of steps keeps this many (audit of 8.47, item 52)
  Studio.UNDO = 200;
  // A painting kept for Undo, as 64 x 64 squares: a square nothing changed in is the one the last copy kept, so a
  // stroke costs only the squares it touched. Squares with nothing painted are null.
  const TILE = 64;
  const lastKept = new WeakMap();   // canvas: its last copy
  Studio.keepPicture = cv => {
    const w = cv.width, h = cv.height, px = new Uint32Array(cv.getContext("2d").getImageData(0, 0, w, h).data.buffer);
    const was = lastKept.get(cv), old = was?.width === w && was.height === h ? was.tiles : null, tiles = [];
    for (let y = 0; y < h; y += TILE) for (let x = 0; x < w; x += TILE) {
      const tw = Math.min(TILE, w - x), th = Math.min(TILE, h - y), t = new Uint32Array(tw * th);
      for (let j = 0; j < th; j++) t.set(px.subarray((y + j) * w + x, (y + j) * w + x + tw), j * tw);
      const o = old?.[tiles.length];
      tiles.push(o && o.every((v, i) => v === t[i]) ? o : t.some(v => v) ? t : null);
    }
    const got = {width: w, height: h, tiles};
    lastKept.set(cv, got);
    return got;
  };
  Studio.putPicture = (kept, cv) => {
    const g = cv.getContext("2d"), w = kept.width, h = kept.height;
    g.clearRect(0, 0, w, h);
    let n = 0;
    for (let y = 0; y < h; y += TILE) for (let x = 0; x < w; x += TILE) {
      const t = kept.tiles[n++];
      if (t) g.putImageData(new ImageData(new Uint8ClampedArray(t.buffer.slice(0)), Math.min(TILE, w - x), Math.min(TILE, h - y)), x, y);
    }
    lastKept.set(cv, kept);
  };
  Studio.picturesSize = steps => {   // (bytes the paintings in these steps take, a shared square counted once)
    const seen = new Set();
    for (const st of steps) for (const p of st.p || []) for (const t of p?.tiles || []) if (t) seen.add(t);
    let n = 0;
    for (const t of seen) n += t.byteLength;
    return n;
  };
  // (0.19) the Studio version these page files are; the server's own is asked for below. A test build left running while
  // it was updated serves new page files from an old program, and things such as picked videos and photos then fail.
  const PAGE_VERSION = "1.07";

  // ---- its styles
  document.head.appendChild(Object.assign(document.createElement("link"), {rel: "stylesheet", href: "/studio/studio.css"}));

  // ---- (8.38) a file chosen for a box that has been drawn again meanwhile: a Studio page can be redrawn while the
  // Windows file window is open (the Lot maker's new lot still loading), and the choice then went to the old box, which
  // nothing listens to. It's handed to the box that took its place.
  const fileBoxes = new WeakSet();
  document.addEventListener("click", e => {
    const box = e.target;
    if (!box.matches?.("input[type=file][id]") || fileBoxes.has(box)) return;
    fileBoxes.add(box);
    box.addEventListener("change", () => {
      if (box.isConnected || !box.files.length) return;
      const now = document.getElementById(box.id);
      if (!now) return toast("Couldn't use that file: the page changed while you were choosing it. Try again.", true);
      now.files = box.files;
      now.dispatchEvent(new Event("change", {bubbles: true}));
    });
  }, true);

  // ---- (8.40) Esc in a full-screen window with nothing left to step back from: the first says so, a second closes the
  // window with its own ×, so whatever that keeps or asks about stays the same. A click, another key or the message
  // going starts again, and a key held down never counts as the second press.
  let escAsked = null;   // {close, msg}
  const escForget = () => { const was = escAsked; escAsked = null; if (was?.msg.isConnected) was.msg.querySelector(".toast-x")?.click(); };
  // (audit of 8.47, item 48) Tab goes round a Studio window, never into the tracker's page hidden behind it. The move is
  // made here each time: left to the browser, a control the list doesn't count (a colour box) could let Tab out.
  Studio.trapTab = (box, e) => {
    const all = [...box.querySelectorAll("button, select, input, textarea, summary, a[href], canvas[tabindex='0'], [tabindex='0']")]
      .filter(x => !x.disabled && x.tabIndex >= 0 && x.getClientRects().length && !x.closest("[inert], [hidden]") && (x.checkVisibility ? x.checkVisibility({visibilityProperty: true}) : true))
      .filter((x, _, list) => x.type !== "radio" || !x.name || (x.checked || !list.some(y => y.type === "radio" && y.name === x.name && y.checked) && list.find(y => y.type === "radio" && y.name === x.name) === x));
    if (!all.length) return;
    e.preventDefault();
    const at = all.indexOf(document.activeElement);
    all[at < 0 ? (e.shiftKey ? all.length - 1 : 0) : (at + (e.shiftKey ? -1 : 1) + all.length) % all.length].focus();
  };
  // (item 50) one message for a window that can't draw in 3D, with what to try
  Studio.no3d = (what = "draw in 3D") => `Couldn't ${what}: this window can't use the PC's graphics. Turn on graphics acceleration in Edge's settings (System and performance), or update the graphics driver, then open the tracker again.`;
  Studio.escClose = (e, close, name) => {
    if (e.repeat || !close) return;
    const again = escAsked?.close === close.id + name && escAsked.msg.isConnected && escAsked.msg.classList.contains("show");
    escForget();
    if (close.disabled) return void toast(close.title);
    if (again) return close.click();
    escAsked = {close: close.id + name, msg: toast(`Press Esc again to close ${name}.`)};
  };
  addEventListener("pointerdown", e => { if (!e.target.closest?.("#toast")) escForget(); }, true);
  addEventListener("keydown", e => {
    if (e.key !== "Escape") return escForget();
    // the keyboard nowhere (its button was drawn again): the window in front hears it, not Scene behind it
    if (e.target !== document.body && e.target !== document.documentElement || document.querySelector("dialog:modal")) return;
    const front = document.querySelector("#studioVideos:not([hidden])") || [...document.querySelectorAll("#studioMaker, #studioLots")].pop();
    if (!front || front.id === "studioLots") return;   // (the Lot maker hears these itself)
    e.preventDefault(); e.stopImmediatePropagation();
    front.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true, cancelable: true, repeat: e.repeat}));
  }, true);

  // ---- the side bar: Scene in the Studio group (Part 7: each part opens itself, every time)
  // (E31) one row, Studio, with its tools folded under it; pressing it opens its page (what each tool makes, with Open)
  // and shows them, and it stays as you leave it
  $("#studioGroup").hidden = false;
  $("#studioGroup .rail-head").remove();
  $("#studioGroup").insertAdjacentHTML("beforeend", `<button class="rail-item" type="button" id="studioHomeBtn" data-also="faces scene videos photo sims make for the game lot maker" title="Pictures, videos and things for the game, made from your Sims" aria-expanded="false" aria-controls="studioTools">`
    + `<span class="ic-slot" data-ic="palette" aria-hidden="true"></span><span class="lbl">Studio</span><span class="fold-chev" aria-hidden="true">›</span></button><div class="rail-sub" id="studioTools"></div>`);
  drawIcons($("#studioGroup"));
  const group = $("#studioTools"), studioFold = on => {
    store.set("studioOpen", on); document.documentElement.toggleAttribute("data-studio-open", on);
    $("#studioHomeBtn").setAttribute("aria-expanded", String(on));
  };
  if ($("#facesBtn")) group.appendChild($("#facesBtn"));   // (8.37) Faces leads Studio
  studioFold(store.get("studioOpen", false));
  $("#studioHomeBtn").onclick = () => {
    const on = !document.documentElement.hasAttribute("data-studio-open") || (panel?.kind !== "studio" && !!group.querySelector("[aria-current]"));
    studioFold(on);
    if (on) { if (data) openPanel({kind: "studio"}); } else if (panel?.kind === "studio") closePanel();
  };
  // ---- (8.37, item 6) the Studio page: one line on what each tool makes, with Open, and the tour offered until taken
  const HOME = [["facesBtn", "Faces", "Your Sims' faces in 3D, and what their babies might look like"],
    ["sceneBtn", "Scene", "Pose Sims together on a lot, add furniture and save a picture or a video"],
    ["videosBtn", "Videos", "Put clips, pictures, titles and music together into a video"],
    ["photosBtn", "Sim maker", "Make a Sim from nothing, a photo or one in your game, and put them in the game"],
    ["makerBtn", "Make for the game", "New colours of hair, clothes, make-up and furniture, walls, floors and more"],
    ["lotMakerBtn", "Lot maker", "Make a lot and put it in the game's lot bin"]];
  Studio.homePanel = () => {
    store.set("startStudio", true);   // Start here's "Try Studio" is done
    $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("palette")}</span><div class="d-title"><h2 id="dName">Studio</h2><p>Pictures, videos and things for the game</p></div>` + closeBtn;
    const fresh = !store.get("studioToured", false);   // (2411) the card below has the tour's button until it's been taken
    $("#dActions").innerHTML = `${fresh ? "" : `<button class="btn small" type="button" data-studio-tour="studio">Take the tour</button>`}<button class="btn small" type="button" data-studio-guide="scene" title="How to do each thing in Studio">Guide</button>`;
    setTabs([]);
    $("#dBody").innerHTML = (!fresh ? "" : `<div class="studio-new"><p><b>New to Studio?</b> The tour shows where each tool is and what it's for, in a minute.</p><button class="btn small primary" type="button" data-studio-tour="studio">Take the tour</button></div>`)
      + `<ul class="studio-home">` + HOME.filter(([id]) => $("#" + id)).map(([id, name, what]) => `<li><span><b>${esc(name)}</b><span class="hint">${esc(what)}</span></span><button class="btn small" type="button" data-studio-home="${id}" aria-label="Open ${esc(name)}">Open</button></li>`).join("") + `</ul>`
      + `<p class="hint">Nothing here changes your game until you choose to put something in it, with the game closed, and each thing put in has Undo in Tracker's changes.</p>`;
  };
  document.addEventListener("click", e => {
    const h = e.target.closest?.("[data-studio-home]");
    if (h) { closePanel(true); return $("#" + h.dataset.studioHome)?.click(); }
    const t = e.target.closest?.("[data-studio-tour]");
    if (t) { $("#studioGuide")?.open && $("#studioGuide").close(); t.dataset.studioTour === "videos" ? window.StudioVideos.tour() : startTour(t.dataset.studioTour); }
  });
  group.addEventListener("click", e => { if (e.target.closest(".rail-item")) store.set("startStudio", true); });
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="sceneBtn" type="button" data-also="pose picture photo shoot set" title="Pose Sims together, add furniture and take pictures (D)" aria-keyshortcuts="D">`
    + `<span class="ic-slot" data-ic="camera" aria-hidden="true"></span><span class="lbl">Scene</span><kbd aria-hidden="true">D</kbd></button>`);
  drawIcons(group);
  KEYS.d = "sceneBtn";   // (D was the old Birthdays button, a Rotation tab since 7.37)
  $("#bdayBtn")?.removeAttribute("aria-keyshortcuts");
  $("#sceneBtn").onclick = () => { if (data) Studio.scene(lookScene()); };   // (8.38: offers whoever's open)
  // (1.07) Videos: the video editor, in Studio's window over Scene
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="videosBtn" type="button" data-also="video editor film movie music video" title="Put clips, pictures, titles and music together into a video">`
    + `<span class="ic-slot" data-ic="video" aria-hidden="true"></span><span class="lbl">Videos</span></button>`);
  drawIcons(group);
  $("#videosBtn").onclick = () => { if (data) Studio.scene({videos: true}); };
  // (Phase 5, P20) Photo Sims: every photo Sim in one list, with what's done to them on their row
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="photosBtn" type="button" data-also="new sim create a sim from a photo sims photos copy a sim clone share find online likeness" title="Make Sims: change, share or put them in the game">`
    + `<span class="ic-slot" data-ic="contact_card" aria-hidden="true"></span><span class="lbl">Sim maker</span></button>`);
  drawIcons(group);
  $("#photosBtn").onclick = () => { if (data) openPanel({kind: "photos"}); };
  KIND_BTN.photos = "photosBtn";
  // (Make for the game, stage 1) one screen for everything Studio makes for the game, opened in this page
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="makerBtn" type="button" data-also="recolour hairstyle photo colours make-up walls floors paintings tables decor songs radio sims2pack" title="New colours, and hair from a photo, for the game">`
    + `<span class="ic-slot" data-ic="edit" aria-hidden="true"></span><span class="lbl">Make for the game</span></button>`);
  drawIcons(group);
  $("#makerBtn").onclick = () => { if (data) Studio.maker(lookWorn()); };
  let makerP = null;
  Studio.makerParts = () => (makerP ||= script("/studio/colourpick.js").then(() => script("/studio/maker.js"))).catch(e => { makerP = null; throw e; });   // (8.37, item 48: one colour picker)
  Studio.maker = async (opts = {}) => {
    try {
      await Studio.makerParts();
    } catch (e) { makerP = null; return toast(couldnt("open Make for the game", e.message), true); }
    await window.StudioMaker.open({hood: current, ...opts});
  };
  // (Phase 6) the Lot maker: lots for the game's lot bin, opened in this page (lotmaker.js)
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="lotMakerBtn" type="button" data-also="lot check lot history build house home lot bin sims2pack room scan floor plan" title="Make a lot and put it in the game's lot bin">`
    + `<span class="ic-slot" data-ic="home_add" aria-hidden="true"></span><span class="lbl">Lot maker</span></button>`);
  drawIcons(group);
  $("#lotMakerBtn").onclick = () => { if (data) Studio.lots(lookLot()); };
  let lotsP = null;
  Studio.lots = async (opts = {}) => {
    try {
      lotsP ||= script("/studio/lotkeep.js").then(() => script("/studio/lotmaker.js"));   // (8.37, item 35: the floor plan picture kept with each lot)
      await lotsP;
    } catch (e) { lotsP = null; return toast(couldnt("open the Lot maker", e.message), true); }
    await window.StudioLots.open({hood: current, ...opts});
  };
  // (Phase 5, P18) a made item from a shared file put in the game from Today: Make for the game's own question and way
  // in (its record and Undo, in Tracker's changes); null when the player says no
  Studio.putWaiting = async (id, onBusy) => {
    try {
      await Studio.makerParts();
    } catch (e) { makerP = null; return {error: couldnt("put it in the game", e.message)}; }
    return window.StudioMaker.putWaiting(id, current, onBusy);
  };

  // ---- (Phase 7) the Studio guide: plain "how do I..." pages, in Help's Studio group and in Studio's own guide
  // (Studio.guide, from Scene's ⋯ menu and the Guide button in each Studio part). Each page: {id, part, t, b}, as
  // index.html's HELP. KEEP UP TO DATE with the buttons' own words.
  const GUIDE_PARTS = [["scene", "Scene"], ["faces", "Faces"], ["photo", "Sim maker"], ["maker", "Make for the game"], ["lots", "Lot maker"],
                       ["moves", "Dances and music videos"], ["videos", "Videos"], ["share", "Sharing"]];
  // (plan 130) deleted videos are kept for Undo until they're cleared: what they take and a way to clear them, in the lists
  // they're deleted from (it was only in Scene's Keys and help). `el` gets the line; nothing when there's nothing kept
  Studio.removedVideos = (el, bytes) => {
    if (!el) return;
    el.innerHTML = bytes > 0 ? `<p class="hint">Videos you've deleted are still kept: ${shSize(bytes)}. <button type="button" class="btn link small" data-gone-clear>Clear them…</button></p>` : "";
    const b = el.querySelector("[data-gone-clear]");
    if (b) b.onclick = async e => {
      e.stopPropagation();
      if (!await ask({title: "Clear deleted videos?", html: "<p>Every video and music video you've deleted goes for good. They can't be put back.</p>", ok: "Clear for good", danger: true})) return;
      try { await api("/api/studio/clear", {what: "removedvideos"}); el.innerHTML = ""; dispatchEvent(new Event("studio-removed-cleared")); toast("Cleared"); } catch (x) { toast(couldnt("clear them", x), true); }
    };
  };
  // (plan 264) why a picture couldn't be opened: a JPEG or PNG that won't open is damaged, not the wrong kind
  Studio.badPicture = f => /^image\/(jpeg|png|webp)$/.test(f?.type || "") || /\.(jpe?g|png|webp)$/i.test(f?.name || "")
    ? "the file looks damaged. Try another copy of it, or another picture." : "it isn't a kind of picture this window can open. Try a JPEG or PNG.";
  Studio.help = [
    {id: "scene", part: "scene", t: "How do I pose Sims together?", b: `
      <p>Open <b>Scene</b> (key D) in the side bar, or press <b>Pose in Scene</b> on Faces, Babies, a Sim's page, a household page or the family tree. Scene opens in a window of its own; add Sims, pets and furniture with <b>Add…</b> under <b>In the scene</b>.</p>
      <p><b>Add…</b> has <b>A household…</b> (a whole household, a legacy line-up, or a couple with their children), <b>New Sim…</b>, <b>From a photo…</b>, <b>Copy a Sim…</b>, and a search box for any Sim, pet or piece of furniture, including Sims who have died (as ghosts), the Sims you've made and furniture from your Downloads. Click a Sim or piece in the picture, or in <b>In the scene</b>, to select it; the panel's tabs then change it. <b>Remove from scene</b> is at the bottom of the panel.</p>
      <p>Three tools sit in the top bar: <b>Select</b> (V), <b>Pose</b> (P) and <b>Camera</b> (L). With Camera, drag to turn and tilt the view, right-drag to slide it, and scroll or <b>+</b> and <b>−</b> to zoom; with nothing selected the arrow keys turn and tilt it, W A S D slide it, <b>Home</b> goes back to the starting view and <b>F</b> fits everyone in. Every 3D view in Studio works the same way. With Select, the arrow keys nudge what's selected, <b>R</b> turns it, Page Up and Page Down raise it, Ctrl+D copies furniture, Ctrl+A selects everything. A right-click on a Sim has <b>Do</b> (things to do with things, like playing the piano; what's missing is added), <b>Sit down on</b>, <b>Hold</b>, <b>Look at</b>, <b>Change outfit</b> and <b>With another Sim</b>; on a seat it offers the Sims who could sit there. <b>View</b> has Front, Side, Top, Close-up, Create-a-Sim and Game portrait, <b>Fit everyone in</b> and <b>Follow the selected Sim</b>. <b>Undo</b> and <b>Redo</b> (Ctrl+Z, Ctrl+Y) undo anything.</p>`},
    {id: "scene-pose", part: "scene", t: "How do I pose a Sim?", b: `
      <p>Select the Sim and open the <b>Pose</b> tab: pick a <b>Body pose</b>, <b>Hands</b>, something for them to hold, or <b>On furniture</b> to sit or lie on a piece in the scene or on the lot. <b>Choose by picture…</b> shows them in each pose. For your own pose, click a part of the body and turn it with the rings or the sliders.</p>
      <p>Drag a ring, or the ball inside it, to turn the joint; Shift turns it finer and Alt in 15° steps. <b>Reset joint</b> puts one joint back, and <b>Same on the other side</b> copies it across. Press <b>P</b> on a hand or foot to pin it while you pose the rest. <b>Quick poses</b> and <b>Saved poses</b> (<b>Save this pose…</b>) are folded below; under <b>More</b> are the body handles to show, <b>Mirror as you pose</b>, <b>Reset pose</b> and copying one side to the other.</p>
      <p><b>On furniture</b> can also add a sofa, a double bed or an armchair and put them on it, or a crib for a baby. Or drag a Sim onto a seat: they sit down as you let go (hold Alt to stand them there). <b>See them move</b> plays the game's own movement for the way they're sitting.</p>
      <p>Something to hold comes with the game's own way of holding it: a phone to the ear, a guitar being played. Where there's more than one, <b>How</b> chooses. <b>Keys and help</b>, under <b>⋯</b> in the top bar, lists every key Scene understands.</p>`},
    {id: "scene-looks", part: "scene", t: "How do I change a Sim's face, outfit or age in Scene?", b: `
      <p>Select the Sim. The <b>Face</b> tab has <b>Expression</b>, <b>Look at</b> and the face sliders; the <b>Clothes</b> tab has <b>Life stage</b>, <b>Outfit</b>, <b>Try on…</b> for any top, bottom, full outfit or hairstyle you have, and <b>Through the ages</b>.</p>
      <p>Changes in Scene stay in the scene: the Sim in your game is never changed. <b>Back to the expression</b> undoes face slider changes, and <b>Their own</b> puts their own outfit back. A pet has a <b>Head</b> tab instead of Face.</p>`},
    {id: "scene-together", part: "scene", t: "How do I make two Sims hug or hold a baby?", b: `
      <p>Select both (Ctrl+click the second) and open the <b>Together</b> tab. Choose a <b>Couple pose</b>, or an <b>Interaction</b> and press <b>Play</b>; <b>Swap roles</b> swaps who does what. <b>Hold this moment</b> stops it where it is and keeps both Sims that way, to change by hand; <b>Look at each other</b> turns their heads.</p>
      <p>Interactions depend on who's selected: holding, picking up and carrying babies and pets, stroking a pet, a slow dance and more. <b>Add their possible child</b> adds a child the two could have. With three or more, <b>Arrange them</b> lines them up in a row, two rows, a half circle or by height, or as a family portrait, wedding, team photo or party, and <b>Everyone looks at the camera</b>. Interactions between two pets aren't in Studio yet.</p>`},
    {id: "scene-setting", part: "scene", t: "How do I choose where a scene takes place?", b: `
      <p>With nothing selected, the <b>Scene</b> tab's <b>Setting</b> chooses what's behind the Sims: a plain colour, a picture (sky, garden, living room…), your own picture, a photo from the Album, a lot's picture, a room with the game's floors and walls, or one of your neighbourhood's lots in 3D.</p>
      <p>The same tab has <b>Light</b>, <b>Weather</b> and shadows on the floor, and folds for music, captions and speech bubbles, and camera effects. A scene can also stand on a lot you're making in the Lot maker (<b>Use in a scene</b> there).</p>`},
    {id: "scene-save", part: "scene", t: "How do I save a picture or a video of a scene?", b: `
      <p>Press <b>Save picture or video</b> in the top bar, choose <b>A picture</b> or <b>A video</b>, then <b>Save picture</b> or <b>Record a clip</b>. It goes to Windows' Downloads folder. To put clips together with titles and music into a finished video, use <b>Add to my video</b> and <b>Videos</b>.</p>
      <p>A picture can be the window's size, 1080p, 4K or another height, as PNG or JPG, and kept on the pages of the Sims in it. <b>Add to a story page</b> and <b>Add to my video</b> (for the video editor) are in the same window. To frame the shot first, choose a <b>Frame</b> (square, 4:5, 16:9 or 9:16) and the rule-of-thirds grid on the Scene tab: Save picture then keeps what's inside the frame.</p>
      <p>For a video with moves, open <b>Movement → Timeline</b> in the top bar: put moments on it (<b>Put it on the timeline</b> in the Moves tab, <b>Camera point here</b> for the camera), then press <b>Save picture or video</b> and <b>Record a clip</b>.</p>`},
    {id: "scene-file", part: "scene", t: "How do I save a scene and come back to it?", b: `
      <p>Click the scene's name, at the left of the top bar, and press <b>Save scene</b> (Ctrl+S). <b>Open or start a scene</b>, in the same menu, lists your saved scenes, with <b>Open</b>, <b>Share</b> and <b>New scene</b>.</p>
      <p>Scene keeps a copy as you go, so closing the window doesn't lose your work. <b>Save as a new scene</b> keeps the one you started from as it was.</p>`},

    {id: "faces-look", part: "faces", t: "How do I look at a Sim's face up close?", b: `
      <p>Open <b>Faces</b> in the side bar and choose a <b>Sim</b>; type part of a name in the box above the list to find them. They're drawn in 3D from the save, with their own hair and clothes. Drag a face to turn it.</p>
      <p>Choose someone under <b>Beside them</b> to see two together, or press <b>Whole household</b> for everyone they live with. <b>Clothes</b>, <b>Expression</b> and <b>Head</b> change how they're shown here; nothing in your game changes.</p>
      <p>Pets are in the list too. A baby is shown as a head only: add them to a scene to see them whole.</p>`},
    {id: "faces-big", part: "faces", t: "How do I see a Sim head to toe, or moving?", b: `
      <p>In Faces, press <b>Pose in Scene</b>, or double-click a face. They stand there head to toe: drag to turn, scroll to zoom in on the face, and choose what they do in the <b>Pose</b> and <b>Moves</b> tabs.</p>
      <p><b>Save picture or video</b> in Scene's top bar keeps what you see, or adds it to one of your videos.</p>`},

    {id: "sim-new", part: "photo", t: "How do I make a Sim from nothing?", b: `
      <p>Open <b>Sim maker</b> in the side bar and press <b>New Sim…</b> (it's in Scene's Add… too). Choose their sex and age, then start from the plain face, one of the game's faces, <b>Random face</b> or <b>Random Sim</b>. The sliders for the head, brows, eyes, nose, mouth, jaw and ears are on the <b>Face</b> tab; skin, eyes, hair, make-up, clothes, glasses and jewellery are on the others. Press <b>Save</b>, then <b>Put in the game</b>.</p>
      <p><b>Put the last face back</b> undoes a new face. For more than one kind of wear, choose it in <b>Clothes for</b> on the <b>Hair and clothes</b> tab. Their name, personality and aspiration are chosen in Create-a-Sim, as the Sim Bin has no place for them.</p>`},
    {id: "sim-copy", part: "photo", t: "How do I copy a Sim and change them?", b: `
      <p>On a Sim's page, press <b>⋯</b>, then <b>Copy this Sim</b>. Or press <b>Copy a Sim…</b> in <b>Sim maker</b>, and choose anyone from child to elder. The copy has their face, skin, eyes, hair, make-up, glasses, jewellery and all their clothes, for you to change. The Sim you copied stays as they are.</p>
      <p>Anything that couldn't be copied is listed in the window. Some Sims' faces, such as the Goths', can't be made with sliders: the copy keeps that shape, and the sliders change it from there. Picking a new face to start from drops it. Some dead relatives in the game's own family trees have only a name and a picture, so they can't be copied.</p>`},
    {id: "sim-wide", part: "photo", t: "How do I move the face sliders further?", b: `
      <p>Tick <b>Wider sliders</b> under the face sliders, or under Scene's own <b>Face</b> sliders. Each then goes as far as the face still looks right, up to twice as far. 100 here is about two thirds of the way along the same slider in Create-a-Sim.</p>
      <p>Unticking it never changes a face: a slider already past 100 stays where it is.</p>`},
    {id: "photo", part: "photo", t: "How do I make a Sim from a photo?", b: `
      <p>Open <b>Sim maker</b> in the side bar and press <b>From a photo…</b> (it's in Scene's Add… too). Choose a photo, their sex and age, and Studio makes a Sim whose face, colours, hair and clothes follow it.</p>
      <p>A clear photo, face on, works best, and a second one from the side helps a lot: <b>Add photos from other angles…</b> takes up to five more. The window goes in steps across the top (Photo, Face, Hair and clothes, Save, In the game), with tabs for <b>Face</b>, <b>Colours</b>, <b>Hair and clothes</b> and <b>Extras</b>. Their photos are kept with them, on this PC only, so you can change them from those photos later: untick <b>Keep the photos with them</b> if you'd rather not.</p>`},
    {id: "photo-likeness", part: "photo", t: "How do I make a Sim look more like the photo?", b: `
      <p>On the <b>Face</b> tab, press <b>Find a closer likeness</b>, or move the sliders for the head, brows, eyes, nose, mouth, jaw and ears yourself. <b>How closely to follow the photo</b> and <b>Bolder features, like a game Sim</b> change how Sim-like the face is.</p>
      <p>If the photo's light makes their skin hard to tell, the Sim is shown in two tones: click the closer. Nothing changes until you do. The <b>Colours</b> tab sets skin, eyes, hair, brows, facial hair and make-up. A man's facial hair is painted <b>As in the photo</b> when it shows some: tick the parts that have hair, and choose how thick and its colour. A long or thick one is a <b>Solid beard</b>: drag the dots until the line follows its edge. <b>Click something white or grey</b> on the photo corrects its colours first. On the <b>Extras</b> tab are glasses and jewellery (choose a necklace yourself: it isn't read from the photo), <b>Shape the glasses to the photo</b> (drag the outline until it sits on the edge of the lenses), age lines, and moles, freckles, scars and birthmarks (<b>Add from the photo</b>, or <b>Place on their face</b> to put one where you click). For a Sim you've already saved, <b>Check for closer matches</b> shows what's changed since, before and after, to take or leave.</p>`},
    {id: "photo-hair", part: "photo", t: "How do I find hair and clothes to match the photo?", b: `
      <p>It's done for you: once the photo is read, the closest hairstyle is put on, and the closest clothes too if the photo shows them from the shoulders to the hips, trousers or a skirt with a top among them. Buns, braids and short cuts are told apart better with the picture-matching model Find online uses: press <b>Get the model</b> in the Hairstyle box. Others are in the lists on the <b>Hair and clothes</b> tab, and <b>Look again</b> searches again. <b>Choose a top, bottom or outfit…</b> lists everything you have, so a top and a bottom can be chosen apart; both go into the game.</p>
      <p>For clothes of the right shape in the wrong colour, tick <b>Match the shape, whatever its colour</b>, then press <b>In the photo's colours…</b>. The top, bottom and shoes are each shown on your Sim in the photo's colour, to change or untick. <b>Put in the game…</b> makes them, with Undo, and your Sim wears them. Patterns and prints aren't copied.</p>
      <p><b>Find online…</b> lists Mod The Sims' newest hair or clothes, closest to the photo first. It reads the site only when you press <b>Look on Mod The Sims</b>, and compares each cover picture with the photo on this PC, which needs a picture-matching model fetched once from the tracker's own GitHub page (<b>Get the model</b>). <b>Try the closest on them</b> puts a few on your Sim without touching the game, and <b>Add</b> checks one and puts it in your Downloads, with the game closed and with Undo. <b>Look in other places too</b> adds links to a few other sites, which open in your browser. Make for the game can also make a hairstyle to the photo (see <b>How do I make new colours for the game?</b>).</p>`},
    {id: "photo-game", part: "photo", t: "How do I put a Sim I've made in the game?", b: `
      <p>Close The Sims 2, open the Sim's window (<b>Change…</b> in Sim maker) and press <b>Put in the game</b> under <b>In the game</b>, then <b>Put them in</b>. They go into the game's Sim Bin, ready to move into a household from Create-a-Family.</p>
      <p>The window lists the steps in the game. Choose their <b>Age in the game</b> first; <b>Eyes in the photo's colour…</b>, <b>Hair in the photo's colour…</b>, <b>Lipstick in the photo's colour…</b>, <b>Glasses in the photo's colour…</b> and the others make those colours for the game too, through Make for the game. Their facial hair, glasses, jewellery and any hair colour you made go in with them. A fit or fat body isn't carried; the window says what was left out. <b>Undo</b> in Tracker's changes takes them out of the Sim Bin again (a Sim already in a household stays there).</p>`},
    {id: "photo-list", part: "photo", t: "Where are all the Sims I've made?", b: `
      <p>In <b>Sim maker</b>, in the side bar: every Sim you've made, with whether they're in the game. Each has <b>Change…</b>, <b>Put in the game…</b>, <b>Share…</b> and <b>Pose in Scene</b>.</p>
      <p>Teens and older also have <b>Find a partner</b>, the single Sims in this neighbourhood who could suit them, and <b>See their children</b>, which opens Babies with them as a parent.</p>`},

    {id: "maker", part: "maker", t: "How do I make new colours for the game?", b: `
      <p>Open <b>Make for the game</b> in the side bar and choose what to make: hair, clothes, furniture, make-up, brows and beards, eye colours, glasses and jewellery, skin tones, paintings, walls and floors, and hairstyles from a made Sim. Pick the game's own item to start from, change its colours, and watch it in 3D as you go.</p>
      <p>To recolour what a Sim already wears, open their page or household, or choose their house on the Map, before you open Make for the game: their hair and clothes are listed first.</p>
      <p><b>Start from</b> has the game's own items, your Downloads, a Sim in Scene, a made Sim or a photo; type in <b>Find</b> to narrow the list. Furniture has the names, prices and groups it has in Buy and Build mode. Under <b>Change it</b>, choose the colour, take one from a photo, or add a pattern. For clothes, <b>Each part on its own</b> gives a top, bottom and shoes a colour each; hair can have streaks, ombré or tips. <b>Front</b>, <b>Side</b>, <b>Back</b> and <b>Turn round</b> turn the preview, and the age buttons show it on each age. The <b>In the game</b> tab says where it will show up in the game.</p>
      <p><b>Roofs, fences and ground</b> and <b>Pet coats</b> work the same way. <b>Furniture from sizes</b> (drawn in 3D as you set them; a bed's mattress and bedding stay the game's), <b>Decor from a photo</b> and <b>New shapes</b> (clothes, hair, glasses and jewellery made longer, looser or larger) are made here too, and go in the game the same way.</p>`},
    {id: "maker-photohair", part: "maker", t: "How do I make a hairstyle from a photo?", b: `
      <p>In Make for the game, choose <b>Hair from a photo</b> and press <b>Open a photo…</b>. Check the hair it tinted, who it's <b>For</b> and what kind of <b>Hair</b> it is, then press <b>Make the hair</b>. It's a new style of its own, in the photo's colour, for adults, elders (in grey), teens, children and toddlers.</p>
      <p>The first time, press <b>Get the hair maker</b>: a large download, once, from the tracker's own GitHub page. It takes about a minute a hair with a graphics card that has 8 GB of memory or more, and about twenty minutes without. Everything is done on this PC, so your photo never leaves it. <b>Remove it from this PC</b>, under <b>The hair maker</b>, gives the space back; hair already in the game stays.</p>
      <p>A clear photo from the front works best, with all of the hair in it and no hat. The back is worked out, as the photo can't show it. If the hair is in a bun, tick <b>It's tied up</b>. If the waves or curls look wrong, choose another kind and press <b>Make it again</b>, which is much quicker. Sims you've made can wear it too: it's in their <b>Hairstyle</b> list. It can't be shared as a recipe, but <b>Sims2Pack</b> works.</p>`},
    {id: "maker-paint", part: "maker", t: "How do I put my own picture or painting on something?", b: `
      <p>In Make for the game, under <b>Your own picture</b>, press <b>Choose a picture…</b>, then set its size, position and how see-through it is. For a painting, choose one of the game's paintings and put your photo in its frame, or a short video, which then plays in the game.</p>
      <p><b>Paint by hand</b> → <b>Paint on its picture</b> lets you paint straight onto the texture with a brush, with <b>Rub out</b> and <b>Clear the painting</b>. Walls and floors can keep the game's light and shade under your picture.</p>`},
    {id: "maker-simlish", part: "maker", t: "How do I turn the writing in a photo into Simlish?", b: `
      <p>In Make for the game, choose your picture, then press <b>Writing into Simlish…</b>. The writing is swapped for made-up letters of the same size, colour and slope. Click a piece to put its real writing back, or press <b>Different letters</b>, then <b>Use it</b>.</p>
      <p>It isn't a translation: Simlish has no meanings, and the letters are the tracker's own. Screens, printed signs and plain lettering come out best. Crowded shop fronts, curved or carved letters and writing over a busy background come out rough. Your picture stays on this PC.</p>`},
    {id: "maker-game", part: "maker", t: "How do I put what I made in the game, and take it out again?", b: `
      <p>Close The Sims 2 and press <b>Put in the game…</b>. It's checked twice, saved into your Downloads folder, and listed with its picture under <b>You've made</b> on Make for the game's first screen. If your game has no Downloads folder yet, the tracker offers to make one. <b>Change it again…</b> opens something as you made it, to change; the new one can take the old one's place.</p>
      <p>To take something out again, press its <b>Undo</b> under You've made, or in <b>Tracker's changes</b> (under Look after). Undo moves the file out of the game into the tracker's data folder; nothing is deleted, and <b>Put it back</b>, in the message after it and on its line, saves the copy into the game again. Undoing an eye colour or a skin tone first names the Sims who have it, since children inherit them.</p>
      <p><b>Put in the game…</b> checks it and saves it; <b>Check only</b> makes the file and checks it as Put in the game would, without saving anything. Tick <b>Smaller file</b> for a file about a quarter of the size.</p>`},
    {id: "maker-song", part: "maker", t: "How do I put a song on the game's radio?", b: `
      <p>In Scene, open <b>⋯ → Put a song in the game…</b>, choose the song (MP3 or WAV) and a station, then <b>Put in the game</b> with the game closed. <b>Undo</b> in Tracker's changes takes it off again.</p>
      <p>It's listed under <b>Songs on the radio</b> in Make for the game. A music video you make can put its song on the radio too.</p>`},
    {id: "maker-friend", part: "maker", t: "How do I give a friend something I made?", b: `
      <p>For a friend who has the tracker, press <b>Share</b> beside it under <b>You've made</b>: their tracker makes it again from their own game's files, so it fits their game. For anyone else, <b>Sims2Pack</b> saves a file they install with the game's Clean Installer.</p>
      <p>A friend's shared file shows under <b>From shared files</b>, and on Today, with <b>Put in the game</b>: it goes in under the same rules as anything made here, with Undo.</p>`},

    {id: "lots", part: "lots", t: "How do I make a lot?", b: `
      <p>Open <b>Lot maker</b> in the side bar and choose a way to start: <b>An empty lot</b> (2 × 3 up to 6 × 6, home or community), <b>From a floor plan</b>, <b>From a real building</b> or <b>From your photos</b>. Each opens the builder, and what you build is kept under <b>Lots you're making</b> as you go.</p>
      <p>When it's ready, press <b>Put in the lot bin…</b> at the top with the game closed (<b>Check only</b> checks it without saving). You then place it from the lot bin in the neighbourhood view, with the game's own tool; the tracker never puts a lot in a neighbourhood itself.</p>`},
    {id: "lots-build", part: "lots", t: "How do I build rooms, walls and a roof?", b: `
      <p>In the builder, pick a tool in the bar above the plan: <b>Room</b>, <b>Wall</b>, <b>Floor</b>, <b>Paint</b>, <b>Roof</b>, <b>Things</b> or <b>Erase</b>, and draw on the plan. <b>Ground floor</b> and <b>Upstairs</b>, in the row above the tools, switch storey; <b>Undo</b>, <b>Redo</b> and <b>Clear</b> are at the end of it. Another <b>Size</b> keeps what you've built if it fits.</p>
      <p>Under <b>Build with</b>, choose the walls and floor to draw with (from your game), a <b>Room size</b> such as a double bedroom or kitchen (or drag to size), a <b>Roof shape</b> and its covering; the game keeps one roof covering for the whole lot. With the Roof tool, <b>Roof over the whole house</b> roofs every closed room at once. <b>Things</b> places doors, windows and furniture copied from the game's own lots (R turns them): press <b>Choose…</b> for all of them with pictures, by group or with <b>Find</b>. For an upstairs, lay its floor first, then go back to <b>Ground floor</b> and choose from <b>Stairs</b> in Things: straight, spiral, sweeping, or built step by step. The floor over the steps opens by itself, and the plan shows where they come out. For a raised house, choose brick sides or your wall under <b>Foundation</b>, lay a floor outside the door for a porch, and put <b>Porch steps</b> (in Things) against its edge. Ground that's too steep shows darker inside a dashed line; gentler slopes are levelled under what you build. <b>The lot so far</b> shows the build cost, a walk check, room checks and how much game memory it adds. <b>Plan</b>, <b>3D</b> and <b>Both</b> choose what you see: the plan, the lot in 3D (the first time takes a few minutes), or the two side by side. In 3D, drag to turn and tilt, scroll to zoom, <b>Home</b> for the starting view.</p>`},
    {id: "lots-plan", part: "lots", t: "How do I build from a floor plan or a real building?", b: `
      <p><b>From a floor plan</b>: choose the plan picture, then follow the steps along the top (Scale, Inside walls, Outside, Decorate, Furnish). <b>Find the scale</b> reads room sizes printed on the plan, or <b>Mark a length…</b> you know; <b>Trace walls</b> puts walls on the lines. To line the picture up, press <b>Move picture</b>, then drag it or use the arrow keys.</p>
      <p><b>From a real building</b>: type a place (an address, a postcode, a position or a map link) and press <b>Find buildings</b>, pick one and <b>Build it</b>. Its outline and storeys come from OpenStreetMap; Find buildings sends OpenStreetMap only the place you typed. <b>Open a map file…</b> uses one you saved from openstreetmap.org instead, without going online. Up to two storeys are built. A photo of the front can place its windows and doors. <b>Scale</b> (Snug, Like the game, Roomy or Life size) sets how many tiles a metre; plans and pictures stay on this PC.</p>`},
    {id: "lots-photos", part: "lots", t: "How do I match walls and floors to a photo or scan of a room?", b: `
      <p>Choose <b>From your photos</b> and <b>Open a photo or video…</b>, pick <b>Walls</b> or <b>Floors</b>, and click the photo: the Lot maker finds the nearest of your game's walls or floors. From a video, pick a frame first.</p>
      <p><b>Open a room scan…</b> takes a room scan saved as JSON (such as an iPhone's RoomPlan); pick several rooms of one home to put them together, upstairs rooms too.</p>`},
    {id: "lots-bin", part: "lots", t: "How do I put a lot in the game?", b: `
      <p>Close The Sims 2 and press <b>Put in the lot bin…</b> at the top; it's checked first. It goes in the lot bin as a new lot; place it from the bin in the neighbourhood view. It's listed under <b>In your lot bin</b>, and <b>Undo</b> is in Tracker's changes.</p>
      <p>Undo takes it out of the lot bin; a lot you've already placed in a neighbourhood stays there. Some kinds of lot wait for a test in the game before they can go in: when one does, the Lot maker says so above Check only, and Check only still shows what would go in. <b>Save as a Sims2Pack</b>, under <b>For another player</b>, makes a file a friend installs with the Clean Installer.</p>`},
    {id: "lots-family", part: "lots", t: "How do I move a family into a lot I made?", b: `
      <p>In the builder, under <b>A family for it</b>, press <b>Choose a family…</b>, tick up to eight made Sims and their ages, then <b>Put in with the family…</b>. The lot and the Sims go in together; if one can't go in, none does.</p>
      <p>The steps to move them in from the game's Lots and Houses and Family Bin are listed afterwards, with <b>Undo all</b>. Make the Sims in Sim maker first.</p>`},
    {id: "lots-check", part: "lots", t: "How do I check my neighbourhood's lots?", b: `
      <p>Open the Lot maker and press <b>Check them</b> under <b>Lots in this neighbourhood</b>: it looks for missing custom content, rooms Sims can't reach, busy lots and lots that crashed the game. For one lot, choose it on the Map before you open the Lot maker: <b>Check this lot</b> and <b>Lot history</b> are then at the top. They're in the lot's panel on the Map too.</p>
      <p><b>A lot's history</b> shows a lot as it is now and in each backup, with pictures of each, so you can see what changed. Pools, lifts and some stairs aren't followed yet when looking for rooms out of reach. The crash explanation can check the lot the game was on when it crashed.</p>`},

    {id: "moves", part: "moves", t: "How do I make Sims dance?", b: `
      <p>Select a Sim in Scene and open the <b>Moves</b> tab. Under <b>Dances</b>, <b>Dance as the game does</b> uses the game's own dances at a dance skill you choose; seventeen of Studio's own, from the Floss to the Chicken dance, are at the end of the list. Those go on the timeline as poses, so you can change any beat by hand.</p>
      <p><b>Hold this moment</b> keeps a pose from a dance, and <b>Put it on the timeline</b> adds the dance to the scene's <b>Timeline</b>, for a video.</p>`},
    {id: "moves-copy", part: "moves", t: "How do I copy a dance from a video?", b: `
      <p>In Scene, press <b>Movement → Dance from a video…</b> and choose a video or photo of the dance (or paste a link to a video file and press <b>Get it</b>). Choose the part with the handles, or <b>Set start here</b> and <b>Set end here</b>, and press <b>Find the people</b>. Say which Sim copies whom, and press <b>Make the copy</b>. A preview plays your Sims beside the video, where you can smooth and change it. Nothing goes into the scene until you press <b>Add to the scene</b>.</p>
      <p>When the video cuts from one shot to another, people are told apart by how they look. Where that isn't sure, it says so. If you picked who to follow, press <b>Check them</b> and click the right person. If you didn't, press <b>See the next one</b>, and if two people have changed places, put them right under <b>Did two people swap numbers partway?</b> People dressed alike are the hardest to tell apart.</p>
      <p>A link is fetched only when you press Get it (MP4 or WebM, up to 200 MB and 5 minutes). To change a movement later, use <b>Smooth and fix…</b> under <b>Copied from a video</b> in the Moves tab, which has the same preview, and <b>Make it loop</b> beside it, which trims it so the end meets the start. Under <b>Copied from a video</b> it also says how the movement was made.</p>
      <p>If the capture helper is set up on this PC, it's chosen first under <b>How to find them</b>. It's usually the most accurate, most of all when someone turns or moves towards or away from the camera, but takes a minute or two, longer for several people. <b>In this window</b> is quicker and can copy the camera's moves. A photo is always read in this window.</p>`},
    {id: "capture-helper", part: "moves", t: "How do I set up the capture helper?", b: `
      <p>The capture helper is an extra for copying people's movement from a video more accurately. You don't need it: Studio copies videos without it. The tracker can't include or download it, because the models it uses may not be passed on, so it's set up by hand, and it takes some confidence with Python.</p>
      <p>It needs an NVIDIA graphics card (it was set up and tested on one with 12 GB of memory), about 16 GB of space, and three free sign-ups, for the body models <b>SMPL</b>, <b>SMPL-X</b> and <b>MANO</b>. Everything in it is for personal, non-commercial use only; read each licence as you sign up.</p>
      <ol><li>Make a folder for it. Put <a href="https://github.com/zju3dv/GVHMR" target="_blank" rel="noopener noreferrer">GVHMR</a> in it as <b>GVHMR</b>, with its Python 3.10 environment beside it as <b>venv</b>, and follow GVHMR's own notes for its models and where they go.</li>
      <li>Put <b>ffmpeg.exe</b> in <b>tools\\ffmpeg\\bin</b> in the same folder.</li>
      <li>For hands as well, add <a href="https://github.com/rolpotamias/WiLoR" target="_blank" rel="noopener noreferrer">WiLoR</a> as <b>WiLoR</b>, with its models. Without it, Studio looks for the hands itself.</li>
      <li>In Windows, add an environment variable called <b>STUDIO_CAPTURE_HELPER</b> with the folder's address, then close the tracker and start it again.</li></ol>
      <p>When the tracker finds it, <b>How to find them</b> appears as you copy a video. GVHMR is written for Linux, so on Windows some of its parts need other versions; its own page is the place to ask.</p>`},
    {id: "moves-mv", part: "moves", t: "How do I make a music video?", b: `
      <p>Press <b>Movement → Dance from a video…</b> in Scene (or <b>Make a music video…</b> in Videos' File menu), then under <b>A whole song: a music video</b>, <b>Choose the song's video…</b> (MP4 or WebM, up to 5 minutes). Pause on each dancer and click them to choose which of your Sims plays them (up to six), press <b>Find them in every shot</b>, then <b>Make the video</b>.</p>
      <p>Where Studio isn't sure who's who, it asks. Choose whether to copy their hands, faces and the camera, the size (720 or 1080 lines) and cuts or cross-fades between shots. When it's done, <b>Save the video…</b> saves the MP4 in Windows' Downloads folder, <b>Add it to a video</b> puts it at the end of one of your videos, and <b>Put this song on the radio…</b> puts the song in the game. <b>Carry on</b> picks up one you started, and opens the scene it was made in if its Sims aren't in this one. Your Sims dance in the scene's setting, and the camera follows the song's own shots. It uses the whole song: to use part of it, add it to a video in <b>Videos</b> and trim it there.</p>`},

    {id: "videos", part: "videos", t: "How do I put clips together into a video?", b: `
      <p>Open <b>Videos</b> in the side bar and press <b>Add…</b>: saved scenes, music videos, video files from this PC, pictures, titles, title cards from the Timeline, and music or sounds, your own files too. Each goes in at the red line. When it's ready, <b>Make the video</b> makes one MP4 and saves it straight away.</p>
      <p>The video is kept as you work, so there's no Save button; <b>File</b> has New video, Open a video, Rename and Delete. A video you delete is kept until you press <b>Clear them</b> under Open a video. From Scene, <b>Videos…</b> under the scene's name opens the editor, and <b>Save picture or video → Add to my video</b> adds a clip. Videos with a Scene clip of a Sim show on that Sim's page, under <b>Studio videos</b>. <b>Guide</b> in the video editor gives a short tour.</p>`},
    {id: "videos-edit", part: "videos", t: "How do I trim clips and add cross-fades?", b: `
      <p>Drag a clip's ends to trim it, or drag the clip to move it (Alt and the arrow keys too); ends snap to the red line and to other clips' ends (hold Alt to place freely), and titles stay with the clip under them. <b>[</b> and <b>]</b> trim the selected clip to start or end at the red line, and <b>Split</b> (S) cuts it there, naming the clip it will cut. Shift+click selects several to remove together; Ctrl and the mouse wheel zoom, and <b>Whole video</b> fits it all in view. To change how two clips join, click the small square between them: cut, cross-fade, through black or white, or slide, and how long.</p>
      <p>Select a clip for its panel: the part used, its length, a slow camera move, how it joins the clip before, and its own sound. <b>Use for every join</b> sets all the joins at once. With nothing selected, the panel sets the video's size (720p or 1080p) and the joins new clips get.</p>`},

    {id: "videos-effects", part: "videos", t: "How do I slow a clip down, or show two at once?", b: `
      <p>Click a clip and choose its <b>Speed</b>; its own sound slows or quickens with it. <b>Show the next clip with this one</b> plays the two together: choose side by side, one above the other, or one small in a corner.</p>
      <p>To change the volume partway, put the red line there and press <b>Change the volume here…</b>. For cuts on the beat, click the music, press <b>Find the beat</b>, then <b>Put the cuts on the beat</b>. Shift+click picks several clips, titles or sounds: drag any of them to move them all.</p>`},
    {id: "share", part: "share", t: "How do I share my Studio work with a friend?", b: `
      <p>Press <b>Share</b> on a made Sim, a scene, a made item, a video or a lot you're making, then <b>Save the file</b>. It goes to Windows' Downloads folder, for a friend who also has the tracker.</p>
      <p>The window lists what's in the file and what's left out. Photos and video of real people go only if you tick them (only send someone's photo or video if they're happy for you to); a made Sim travels as their face as a Sim, not the photo. Neighbourhood Sims and radio songs stay out. <b>Export all my Studio work</b>, under Versions &amp; backups → Storage, puts everything in one file.</p>`},
    {id: "share-open", part: "share", t: "How do I open something a friend shared?", b: `
      <p>Press <b>Ctrl+O</b>, or <b>Open a shared file…</b> in Sim maker, Make for the game, Videos or Versions &amp; backups → Storage, and choose the file. You see what's in it before <b>Add to my Studio</b>; nothing of yours is replaced.</p>
      <p>Made items wait in Make for the game (and on Today) until you put them in the game yourself. A shared lot joins your Lots you're making.</p>`},
  ];
  // the guide on its own, in a box over whatever Studio part is open: the same pages, searchable, opened at one
  Studio.guide = (at = "") => {
    let d = $("#studioGuide");
    if (!d) {
      d = Object.assign(document.createElement("dialog"), {id: "studioGuide", className: "ask studio-guide"});
      d.setAttribute("aria-labelledby", "sgTitle");
      document.body.appendChild(d);
      d.addEventListener("input", e => { if (e.target.id === "sgQ") helpFilterIn(d, e.target.value); });
      d.addEventListener("click", e => {
        const j = e.target.closest("[data-sg-jump]");
        if (j) d.querySelector(`[data-page="${j.dataset.sgJump}"]`)?.scrollIntoView({behavior: smooth(), block: "start"});
        if (e.target.closest("[data-help-clear]")) { d.querySelector("#sgQ").value = ""; helpFilterIn(d, ""); d.querySelector("#sgQ").focus(); }
        if (e.target.closest("[data-sg-close]")) d.close();
      });
    }
    const part = Studio.help.find(p => p.id === at)?.part;
    const tour = part === "videos" && window.StudioVideos?.isOpen ? ["videos", "Take the video editor's tour"] : part === "lots" ? ["lotmaker", "Take the Lot maker tour"] : ["studio", "Take the Studio tour"];
    d.innerHTML = `<h2 id="sgTitle">The Studio guide</h2><p class="sg-tour"><button class="btn small" type="button" data-studio-tour="${tour[0]}">${tour[1]}</button> <span class="hint">where each part is, in a minute</span></p><div class="help">`
      + `<div class="search help-search">${ic("search")}<label class="sr" for="sgQ">Search the Studio guide</label><input type="search" id="sgQ" placeholder="Search the guide…" autocomplete="off"></div>`
      + `<nav class="help-toc" aria-label="Guide topics">${GUIDE_PARTS.map(([k, n]) => `<button class="chip-btn" type="button" data-sg-jump="${Studio.help.find(p => p.part === k).id}">${esc(n)}</button>`).join("")}</nav>`
      + `<p class="hint help-none" hidden>Nothing in the guide matches that. Try one word, such as “picture” or “roof”. <button class="btn link small" data-help-clear type="button">Clear search</button></p>`
      + GUIDE_PARTS.map(([k, n]) => `<section class="help-sec"><h3 class="help-group">${esc(n)}</h3>${Studio.help.filter(p => p.part === k).map(helpPageHtml).join("")}</section>`).join("")
      + `</div><div class="ask-btns"><button class="btn" type="button" data-sg-close>Close</button></div>`;
    foldMore(d);
    if (!d.open) d.showModal();
    const page = at && d.querySelector(`[data-page="${at}"]`);
    if (page && at !== Studio.help[0].id) { page.querySelectorAll("details.more").forEach(x => { x.open = true; }); page.scrollIntoView({block: "start"}); }
    else d.querySelector("#sgQ").focus();
  };
  // a part's own Guide button (Scene's ⋯ menu, the Lot maker, Make for the game, Videos, Photo Sims): before the
  // part's own click handling, which doesn't know it
  document.addEventListener("click", e => { const g = e.target.closest?.("[data-studio-guide]"); if (g) { e.preventDefault(); g.closest(".sc-menu")?.querySelector("[data-sc-menu]")?.focus({preventScroll: true}); Studio.guide(g.dataset.studioGuide); } }, true);

  // ---- (phase 4.3, 4.4) sharing: one file a friend with the tracker can open, and Export all my Studio work. The
  // server chooses what goes in (studio/sharing.py); photos and video of real people go only when ticked here.
  const shSize = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : n >= 1e6 ? Math.round(n / 1e6) + " MB" : Math.max(1, Math.round(n / 1e3)) + " KB";
  const shList = (head, lines) => lines?.length ? `<h3 class="sh-h">${head}</h3><ul class="sh-list">${lines.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  const SH_WHAT = {photo: "A made Sim to send to a friend who also has the tracker.", scene: "A scene to send to a friend who also has the tracker.",
                   made: "Made items to send to a friend who also has the tracker. Their tracker makes them again from their own game.",
                   video: "A video project to send to a friend who also has the tracker.",
                   lot: "A lot to send to a friend who also has the tracker. Their Lot maker builds it from their own game's walls, floors and things.",
                   all: "One file with all your Studio work, for moving to another PC or keeping safe."};
  // "2026-12-13" -> the date written as the tracker writes dates (vDate, D15); anything else as it is
  const shDate = d => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(String(d)); return m ? vDate(new Date(+m[1], +m[2] - 1, +m[3]).getTime() / 1000) : String(d); };
  Studio.share = async (kind, ids = [], made = [], hood = "") => {
    let plan;
    try { plan = await api("/api/studio/share/plan", {kind, ids, made, ...(hood ? {hood} : {})}); } catch (e) { return toast(couldnt("get it ready to share", e), true); }
    if (plan.error) return toast(plan.error, true);
    const ticks = plan.private.map((p, i) => `<label class="sh-tick"><input type="checkbox" data-sh-key="${esc(p.key)}"${p.ticked ? " checked" : ""}> <span>${esc(p.label)}${p.size ? ` <span class="hint">(${shSize(p.size)})</span>` : ""}</span></label>`).join("");
    const html = `<p>${SH_WHAT[kind] || ""}</p>` + shList("In the file", plan.lines) + shList("Left out", plan.left_out)
      + (plan.needs?.length ? shList("Your friend needs these too", [...new Set(plan.needs.map(x => x.what))].map(w => { const n = new Set(plan.needs.filter(x => x.what === w).map(x => x.name)).size; return n > 1 ? `${n} of: ${w}` : `A ${w}`.replace(/^A (custom (clothes|glasses|earrings|eyebrows|brows|stubble|eyeshadow|eyeliner|blush|lipstick|facial hair|nose jewellery))/, "$1").replace(/^c/, "C"); }))
        + `<p class="hint">They come from your Downloads folder and aren't in the file. Without them your friend sees the game's choice instead.</p>` : "")
      + (ticks ? `<h3 class="sh-h">${kind === "all" ? "Your own photos and video" : "Photos and video of real people"}</h3>${ticks}`
        + `<p class="hint">${kind === "all" ? "This file is for you. It can hold your own photos, so use Share to send things to others." : `Left out unless you tick them. ${esc(plan.hint)}`}</p>` : "")
      + `<p class="hint" id="shSize">About ${shSize(plan.size + plan.private.reduce((n, p) => n + (p.ticked ? p.size : 0), 0))}.</p>`;
    const asked = ask({title: kind === "all" ? "Export all my Studio work" : `Share ${/“/.test(plan.title) ? plan.title : `“${plan.title}”`}`, html, ok: "Save the file"});
    const box = $("#ask"), on = () => [...box.querySelectorAll("[data-sh-key]")].filter(x => x.checked).map(x => x.dataset.shKey);
    let include = on();
    box.querySelectorAll("[data-sh-key]").forEach(x => x.onchange = () => {
      include = on();
      const n = plan.size + plan.private.reduce((t, p) => t + (include.includes(p.key) ? p.size : 0), 0);
      const el = box.querySelector("#shSize"); if (el) el.textContent = `About ${shSize(n)}.`;
    });
    if (!await asked) return;
    const note = toast("Making the file…", false, 60000);
    let got;
    try { got = await api("/api/studio/share/make", {kind, ids, made, include, ...(hood ? {hood} : {})}); } catch (e) { got = {error: couldnt("make the file", e)}; }
    note?.remove();
    if (got.error) return toast(got.error, true);
    const a = Object.assign(document.createElement("a"), {href: `/api/studio/share/file?token=${got.token}`, download: got.name});
    document.body.append(a); a.click(); a.remove();
    toast(`Saving “${got.name}” (${shSize(got.size)}) to Windows' Downloads folder.`, false, 8000);
  };
  // Open a shared file: sent to the tracker in pieces, checked whole, shown, and only added on Add to my Studio
  Studio.openShared = (onDone) => {
    const inp = Object.assign(document.createElement("input"), {type: "file", accept: ".s2tshare,.zip"});
    inp.onchange = async () => {
      const f = inp.files?.[0];
      if (!f) return;
      const PIECE = 2_500_000;
      let token = "", stopped = false;   // (8.35) Stop on the message, and how far from 2 MB
      let note = toast(`Opening “${f.name}”…`, false, 600000, {action: {label: "Stop", run: () => { stopped = true; note = null; }}});
      const fail = msg => { note?.remove(); if (token) api("/api/studio/share/upload", {op: "cancel", token}).catch(() => {}); toast(msg, true); };
      try {
        const st = await api("/api/studio/share/upload", {op: "start", size: f.size});
        if (st.error) return fail(st.error);
        token = st.token;
        const stop = () => { api("/api/studio/share/upload", {op: "cancel", token}).catch(() => {}); toast(`Stopped opening “${f.name}”.`); };
        for (let at = 0; at < f.size; at += PIECE) {
          if (stopped) return stop();
          const buf = new Uint8Array(await f.slice(at, at + PIECE).arrayBuffer());
          let bin = ""; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
          const r = await api("/api/studio/share/upload", {op: "add", token, at, data: btoa(bin)});
          if (r.error) return fail(r.error);
          if (f.size > 2e6 && note) note.querySelector("span").textContent = `Opening “${f.name}”: ${Math.floor(100 * (at + buf.length) / f.size)}%`;
        }
        if (stopped) return stop();
        const pv = await api("/api/studio/share/read", {token, hood: current});
        note?.remove(); note = null;
        if (pv.error) { token = ""; return toast(pv.error, true); }
        const WORDS = {photo: "Sims", scene: "A scene", made: "Made items", video: "A video project", all: "All of someone's Studio work", lot: "A lot"};
        const html = `<p>${esc(WORDS[pv.kind] || "Studio work")} shared from Sims 2 Tracker ${esc(pv.made_with || "")}${pv.made ? ` on ${esc(shDate(pv.made))}` : ""}.</p>`
          + shList("Will be added to your Studio", pv.adds) + shList("Not on this PC", pv.missing)
          + (pv.made_items ? `<h3 class="sh-h">Made items for your game</h3><p>${pv.made_items === 1 ? "1 made item" : `${pv.made_items} made items`}. ${pv.made_items === 1 ? "It's" : "They're"} made again from your own game's files and checked like everything Studio makes, and ${pv.made_items === 1 ? "goes" : "go"} into your game only when you press <b>Put in the game</b> in Make for the game, with Undo.</p>` : "")
          + shList("Left out by the sender", pv.left_out)
          + `<p class="hint">Nothing of yours is replaced: anything already here stays as it is.</p>`;
        if (!await ask({title: `Open “${pv.title || f.name}”`, html, ok: "Add to my Studio"})) { api("/api/studio/share/upload", {op: "cancel", token}).catch(() => {}); return; }
        const got = await api("/api/studio/share/add", {token, hood: current});
        if (got.error) return toast(got.error, true);
        toast(got.added.length ? `Added ${got.added.join(", ")}.` : "Everything in it was here already.", false, 10000);
        onDone?.(got);
      } catch (e) { fail(couldnt("open the file", e)); }
    };
    inp.click();
  };

  // ---- opening a part
  Studio.open = (part, opts = {}) => {
    if (!data) return;
    if (part === "faces") return openPanel({kind: "faces", a: opts.a || "", b: opts.b || ""});
    if (part === "babies") return openPanel({kind: "baby", a: opts.a, b: opts.b});
    if (part === "scene") return Studio.scene(opts);
    if (part === "videos") return Studio.scene({...opts, videos: opts.videos || true});
    if (part === "maker") return Studio.maker(opts);
    if (part === "photos") return openPanel({kind: "photos"});
  };
  // (Phase 5, P20) the Photo Sims page: their face, age, when made, whether they're in this neighbourhood's game (with
  // Undo), and Change, Share, Pose in Scene and Put in the game on each row. Change and Put in the game open the photo
  // window in Scene, where the game's own steps are.
  const PHOTO_AGES_WORDS = {"Young Adult": "Young adult"};
  Studio.photosPanel = async () => {
    const shown = panel, hood = current, gone = () => panel !== shown || current !== hood;
    $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("person")}</span><div class="d-title"><h2 id="dName">Sim maker</h2><p>Sims you make here, kept in Studio</p></div>` + closeBtn;
    $("#dActions").innerHTML = `<button class="btn small primary" type="button" id="phBlank">New Sim…</button><button class="btn small" type="button" id="phNew">From a photo…</button><button class="btn small" type="button" id="phCopy">Copy a Sim…</button><button class="btn small" type="button" id="phOpen">Open a shared file…</button><button class="btn small" type="button" data-studio-guide="photo" title="How to make, change and share made Sims">Guide</button>`;
    setTabs([]);
    $("#phNew").onclick = () => Studio.scene({maker: "photo", back: "photos"});
    $("#phBlank").onclick = () => Studio.scene({maker: "new", back: "photos"});   // (N1)
    $("#phCopy").onclick = () => Studio.scene({maker: "copy", back: "photos"});   // (N2)
    $("#phOpen").onclick = () => Studio.openShared(() => { if (panel?.kind === "photos") renderPanel(); });
    if (!shown.list) $("#dBody").innerHTML = loadingHtml("Reading the Sims you've made");
    let list, inGame;
    try { [list, inGame] = await Promise.all([api("/api/studio/photosims"), api(`/api/studio/photosim/ingame?hood=${encodeURIComponent(hood)}`).catch(() => ({sims: []}))]); }
    catch (e) { if (!gone()) $("#dBody").innerHTML = errorCard("Couldn't read the Sims you've made", e, () => !gone() && renderPanel()); return; }
    if (gone()) return;
    shown.list = photoList = list.sims || [];
    if (shown.partner) { const x = photoParents().find(v => v.id === shown.partner); if (x) return photoPartner(x); shown.partner = ""; }
    const sims = shown.list.slice().sort((a, b) => (b.made || 0) - (a.made || 0)), recs = inGame.sims || [];
    for (const id of ["phNew", "phBlank", "phCopy"]) $("#" + id).hidden = !sims.length;   // (2411) with none yet, the button is under the words instead
    if (!sims.length) {
      $("#dBody").innerHTML = `<div class="empty"><h2>You haven't made any Sims yet</h2>Start with a plain face, a photo of someone, or a copy of a Sim in your game. Then pose them in Scene, share them or put them in the game.`
        + `<p><button class="btn small primary" type="button" data-ph-start="new">New Sim…</button> <button class="btn small" type="button" data-ph-start="photo">From a photo…</button> <button class="btn small" type="button" data-ph-start="copy">Copy a Sim…</button></p></div>`;
      return;
    }
    $("#dBody").innerHTML = `<p class="hint">${sims.length === 1 ? "1 Sim" : `${sims.length} Sims`}. Ones marked “In the game” are in Create-a-Sim's Sim Bin.</p><p class="hint" id="phWait" role="status" hidden></p>`
      + `<div class="ph-list">` + sims.map(x => {
        const mine = recs.filter(r => r.tag === x.id), last = mine[mine.length - 1];
        // one line a Sim: their face, who they are, the two things done most, and the rest under ⋯
        const item = (attr, label, small) => `<button type="button" class="menu-item" ${attr}>${label}<small>${small}</small></button>`, called = esc(x.name || "A photo Sim");
        return `<div class="ph-row" data-ph="${esc(x.id)}"><span class="face ${x.sex === "m" ? "Male" : "Female"} ph-face" aria-hidden="true">${esc([...(x.name || "?")][0].toUpperCase())}</span>`
          + `<div class="ph-who"><b title="${called}">${called}</b><small>${esc(PHOTO_AGES_WORDS[x.age] || x.age || "Adult")}${x.made ? ` · <span title="Made ${esc(when(x.made))}">made ${esc(whenDay(x.made))}</span>` : ""}</small>`
          + `<small>${last ? `In the game${last.state === "pending" ? " (waiting for the game to read it)" : ""}` : "Not in the game"}</small></div>`
          + `<div class="ph-acts"><button class="btn small subtle" type="button" data-ph-edit>Change…</button><button class="btn small subtle" type="button" data-ph-pose>Pose in Scene</button>`
          + `<details class="menu"><summary class="btn small subtle" aria-label="More for ${called}" title="More">${ic("more_horizontal")}</summary><div class="menu-panel">`
          + (last ? item("data-studio-changes", "Undo in Tracker's changes", "Undo for everything the tracker put in the game") : item("data-ph-game", "Put in the game…", "Into this neighbourhood's Sim Bin"))
          + item("data-ph-share", "Share…", "One file to send to a friend with the tracker")
          + (PARENT_AGES.test(x.age || "Adult") ? item("data-ph-partner", "Find a partner", "Single Sims here who could be their partner") + item("data-ph-kids", "See their children", "Their possible children, in Babies") : "") + `</div></details></div></div>`;
      }).join("") + `</div>`;
    photoFaces(sims, hood);
  };
  // Their faces, drawn as the game would show them (most have no photo kept, and none has a portrait): one at a time, only
  // the rows in sight, each kept until its Sim is changed. Until a face is drawn, or where it can't be, the row has their initial.
  const facePics = new Map();
  let faceWatch = null;
  async function photoFace(x, hood) {
    const got = await api(`/api/studio/photo/face.json?view=face&lists=0&hood=${encodeURIComponent(hood)}&age=${encodeURIComponent(x.age || "Adult")}&id=${encodeURIComponent(x.id)}`);
    if (got?.error || !got?.face) throw new Error(got?.error || "no face");
    if (got.portrait?.lights?.length) F3D_LOOK = got.portrait;
    const cv = document.createElement("canvas"), view = f3dView(cv, got.face, null, null, {size: [160, 194]});
    try {
      if (!view) throw new Error("no 3D here");
      await Promise.race([view.loaded, new Promise((_, no) => setTimeout(() => no(new Error("its textures didn't arrive")), 20000))]);
      return cv.toDataURL("image/jpeg", 0.9);
    } finally { view?.close(); }
  }
  function photoFaces(sims, hood) {
    faceWatch?.disconnect();
    const key = x => hood + JSON.stringify(x), shown = panel, wait = [];
    const put = (el, src) => { if (el.isConnected) el.outerHTML = `<img class="${el.className}" alt="" src="${src}">`; };
    let busy = false;
    const next = async () => {
      if (busy) return;
      busy = true;
      // (1826: the first ever can take two minutes, as the game's 3D files are read, and nothing said so)
      const line = $("#phWait"), slow = setTimeout(() => { if (line?.isConnected) { line.hidden = false; line.textContent = "Drawing their faces. The first time can take a couple of minutes."; } }, 2500);
      const drawn = () => { clearTimeout(slow); if (line) line.hidden = true; };
      for (let job; panel === shown && (job = wait.shift());) {
        const [el, x] = job;
        if (!el.isConnected) continue;
        try { const src = await photoFace(x, hood); facePics.set(key(x), src); put(el, src); } catch (e) { console.warn("a photo Sim's face", e); }
        drawn();
      }
      drawn(); busy = false;
    };
    faceWatch = new IntersectionObserver(list => {
      for (const v of list) if (v.isIntersecting) { faceWatch.unobserve(v.target); wait.push([v.target, sims.find(x => x.id === v.target.closest("[data-ph]").dataset.ph)]); }
      next();
    }, {root: $("#dBody"), rootMargin: "80px"});
    for (const el of $("#dBody").querySelectorAll("span.ph-face")) {
      const x = sims.find(v => v.id === el.closest("[data-ph]").dataset.ph), had = facePics.get(key(x));
      if (had) put(el, had); else faceWatch.observe(el);
    }
  }
  // (audit of 8.47, item 47) back from Studio's window, which may have made, renamed or put one in the game: read again
  const photosAgain = () => { if (panel?.kind === "photos" && !panel.partner && !$("#ask").open) keepFocus(() => Studio.photosPanel()); };
  for (const ev of ["focus", "studio-scene-closed"]) addEventListener(ev, photosAgain);
  // (1408) and as soon as another window changes them: side by side, this one never gets the focus
  const PHOTOS = window.BroadcastChannel ? new BroadcastChannel("studio-photos") : null;
  if (PHOTOS) PHOTOS.onmessage = photosAgain;
  Studio.photosChanged = () => { PHOTOS?.postMessage(1); };
  // (2391) Scene's and Videos' menus take the arrow keys, as the tracker's own do. Before Scene hears them: there they move a Sim
  document.addEventListener("keydown", e => {
    const at = e.target, menu = !e.altKey && !e.ctrlKey && !e.metaKey && /^(ArrowDown|ArrowUp|Home|End)$/.test(e.key) && at.closest?.(".sc-menu"), pop = menu && menu.querySelector(".sc-menu-pop:not([hidden])");
    if (!pop || at.matches("select, input:not([type=checkbox]), textarea")) return;
    const items = [...pop.querySelectorAll("button:not([disabled]), a[href], summary, input, select")].filter(x => x.offsetWidth), i = items.indexOf(at), n = items.length;
    if (!n) return;
    e.preventDefault(); e.stopPropagation();
    items[e.key === "Home" ? 0 : e.key === "End" ? n - 1 : e.key === "ArrowDown" ? (i + 1) % n : (i < 1 ? n : i) - 1].focus();
  }, true);
  // (N2) Copy this Sim, on a Sim's page: whether they can be (children and older, pets not), and the window with their copy in it
  Studio.copySim = x => !x.gone && !x.species && ["Child", "Teen", "Young Adult", "Adult", "Elder"].includes(x.age);
  document.addEventListener("click", e => {
    const b = e.target.closest?.("[data-sim-copy]"), x = b && simsByGuid().get(b.dataset.simCopy);
    if (x) Studio.scene({maker: {copy: {hood: current, guid: x.guid, name: fullName(x)}}});
  });
  document.addEventListener("click", async e => {
    if (panel?.kind !== "photos") return;
    const t = e.target.closest("[data-ph-start],[data-ph-edit],[data-ph-game],[data-ph-share],[data-ph-pose],[data-ph-partner],[data-ph-kids],[data-ph-all],[data-ph-with]");
    if (!t || !$("#dBody").contains(t)) return;
    const id = t.closest("[data-ph]")?.dataset.ph;
    if (t.dataset.phStart) return Studio.scene({maker: t.dataset.phStart, back: "photos"});
    if (t.hasAttribute("data-ph-edit") || t.hasAttribute("data-ph-game")) return Studio.scene({maker: {photo: id, game: t.hasAttribute("data-ph-game")}, back: "photos"});
    if (t.hasAttribute("data-ph-share")) return Studio.share("photo", [id]);
    if (t.hasAttribute("data-ph-pose")) return Studio.scene({photos: [id]});
    if (t.hasAttribute("data-ph-partner")) return openPanel({kind: "photos", partner: id});
    if (t.hasAttribute("data-ph-all")) return openPanel({kind: "photos"});
    if (t.hasAttribute("data-ph-kids")) return openPanel({kind: "baby", pa: id});
    if (t.dataset.phWith) return openPanel({kind: "baby", pa: panel.partner, a: t.dataset.phWith, b: t.dataset.phWith});   // (the photo Sim takes the first place)
  });
  // (8.38) Find a partner for a photo Sim: the single Sims here they could date, by what a photo can tell. They have no
  // turn-ons, sign or aspiration until they're in the game, so it's who'd be attracted to them, and to their hair.
  function photoPartner(x) {
    const me = {guid: "", first: x.name || "A photo Sim", gender: x.sex === "m" ? "Male" : "Female", age: x.age || "Adult", career: "-",
      genes: {hair: [(x.hair || "").replace(/^./, c => c.toUpperCase())]}}, teen = me.age === "Teen";
    const pool = data.sims.filter(o => canDate(o) && !isTaken(o) && (o.first || o.last) && teen === (o.age === "Teen"))
      .map(o => ({o, like: likesGender(o, me), hits: turnHits(o.turn_ons, me), offs: turnHits(o.turn_offs, me)}));
    const score = p => (p.like === false ? -10 : p.like ? 2 : 0) + p.hits.length * 3 - p.offs.length * 3 + (p.o.playable ? 1 : 0);
    pool.sort((p, q) => score(q) - score(p) || fullName(p.o).localeCompare(fullName(q.o)));
    const LIMIT = 60, to = me.gender === "Male" ? "men" : "women", say = p => [p.like === false ? `Not attracted to ${to}` : p.like ? `Attracted to ${to}` : "", p.hits.length ? `Likes ${p.hits.join(", ")}` : "", p.offs.length ? `Put off by ${p.offs.join(", ")}` : ""].filter(Boolean).join(" · ") || "Nothing either way";
    $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("heart")}</span><div class="d-title"><h2 id="dName">A partner for ${esc(me.first)}</h2><p>Made Sim · single Sims they could date or marry</p></div>` + closeBtn;
    $("#dActions").innerHTML = "";
    $("#dBody").innerHTML = `<p><button class="btn small" type="button" data-ph-all>‹ All the Sims you've made</button></p>`
      + `<p class="hint">Sorted by who'd be attracted to ${esc(me.first)} and likes their hair colour. Turn-ons, star sign and aspiration are chosen in Create-a-Sim, so they aren't counted yet.</p>`
      + (pool.length ? pool.slice(0, LIMIT).map(p => `<div class="rel-row">${faceHtml(p.o)}<div class="who2"><button class="simlink" data-open-sim="${p.o.guid}">${esc(fullName(p.o))}</button> ${whereTag(p.o)}`
          + `<small>${esc([p.o.age, p.o.aspiration && p.o.aspiration + " aspiration", p.o.zodiac].filter(Boolean).join(" · "))}</small><small class="chem">${esc(say(p))}</small></div>`
          + `<button class="btn small" type="button" data-ph-with="${p.o.guid}" title="A possible child of the two">Their children</button></div>`).join("")
        + (pool.length > LIMIT ? `<p class="hint">And ${pool.length - LIMIT} more.</p>` : "")
        : `<div class="empty"><h2>Nobody to show</h2>There are no single ${teen ? "teens" : "adults"} in this neighbourhood.</div>`);
  }
  // (8.37, item 27) Tracker's changes is the one place with Undo for what Studio made; Studio's lists link to it.
  // Make for the game and the Lot maker keep their work (drafts, kept lots), so they close first.
  document.addEventListener("click", async e => {
    if (!e.target.closest?.("[data-studio-changes]")) return;
    if (window.StudioMaker?.state?.open) { await window.StudioMaker.close(); if (window.StudioMaker.state.open) return; }
    if (window.StudioLots?.state?.open) { await window.StudioLots.close(); if (window.StudioLots.state.open) return; }
    openPanel({kind: "changes"});
  });
  // Scene and its maths are loaded the first time Scene opens (Faces and Babies never load them)
  let loading = null;
  const script = src => new Promise((ok, fail) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => fail(new Error("its files didn't load"))})));
  script("/studio/bigsend.js").catch(() => {});   // (audit of 8.47, item 6: requests too big to send whole)
  script("/studio/leaving.js").catch(() => {});   // (audit of 8.47, item 5: what closing would lose, in this window and Studio's)
  script("/studio/videoconvert.js").catch(() => {});   // (8.47: a video this window can't read, converted by Windows)
  script("/studio/sliders.js").then(() => window.StudioSliders.watch(document.body)).catch(() => {});   // (8.37, item 49: a number beside every Studio slider)
  // (0.45) Scene in a window of its own: the tracker's page again, opened as "?studio=1" in a window named for Studio,
  // which opens Scene by itself once the neighbourhood is read and closes when Scene does. From the tracker's window,
  // Scene opens there (or that window comes to the front and opens what was asked for); Faces and Babies stay here.
  // Where no window can be opened (the browser refused one), Scene opens in this page as before. Studio.here: Scene
  // in this page whatever (the page checks use it).
  const IN_WINDOW = new URLSearchParams(location.search).get("studio") === "1";
  Studio.inWindow = IN_WINDOW;
  // (1084) what this window was opened with, taken once; ones never taken (a window closed as it opened) go after a minute.
  // (1109) with what was asked for up to 3 s before it, whose own address this one took the place of: [ask, ...], the oldest
  // first. (1113: "s2tp.", as prefs.js's own notes are, so it's never taken for a setting)
  const ASK = "s2tp.studioAsk.", ASK_JUST = 3000;
  const askLeft = Studio.askLeft = (id = location.hash.slice(1)) => {
    let got = [];
    try {
      const left = Object.keys(localStorage).filter(k => k.startsWith(ASK)).map(k => { let v = null; try { v = JSON.parse(localStorage.getItem(k)); } catch {} return [k, v]; });
      const own = /^[a-z0-9]+$/.test(id) && left.find(([k]) => k === ASK + id)?.[1];
      if (own) got = left.filter(([, v]) => v?.at <= own.at && v.at > own.at - ASK_JUST).sort((a, b) => a[1].at - b[1].at || (a[1] === own) - (b[1] === own));
      for (const [k, v] of left) if (got.some(g => g[0] === k) || !(Date.now() - v?.at < 60000)) localStorage.removeItem(k);
    } catch {}
    return got.map(([, v]) => v.ask).filter(a => a && typeof a === "object");
  };
  const WIN_SIZE = () => store.get("studioWin", {w: Math.min(1600, screen.availWidth - 40), h: Math.min(1000, screen.availHeight - 40)});
  function toWindow(opts) {
    const {w, h} = WIN_SIZE();
    let win = null;
    try { win = window.open("", "s2studio", `popup=yes,width=${w},height=${h}`); } catch { win = null; }
    if (!win) return false;
    Studio.win = win;
    const ask = {...(opts || {}), hood: (opts || {}).hood || current};   // (Scene opens on this window's neighbourhood)
    // (a window just opened, still loading, or on another address (the tracker started again on a new port) is sent
    // to the Studio page with what to open; one that's ready is told, without starting again)
    let ready = false;
    try { ready = !!win.Studio?.inWindow && win.location.origin === location.origin; } catch { ready = false; }
    if (ready) win.postMessage({studioScene: ask}, location.origin);
    else {   // (what to open is left in this browser's store and the address only says which: a link from another site can't open a scene of its own)
      const id = Math.random().toString(36).slice(2);
      try { localStorage.setItem(ASK + id, JSON.stringify({ask, at: Date.now()})); } catch {}   // (1084: each under its own name, so a second one asked for at once doesn't take the first's; and not a setting, so not through store)
      win.location.replace(`${location.origin}/?studio=1#${id}`);
    }
    try { win.focus(); } catch {}
    return true;
  }
  Studio.scene = async (opts = {}) => {
    if (!IN_WINDOW && !Studio.here && toWindow(opts)) return;
    return sceneHere(opts);
  };
  // (Scene's scripts without opening it: hair from a photo uses its face and hair finders; 2323)
  const sceneScripts = Studio.sceneScripts = async () => {
    loading ||= script("/studio/s3math.js").then(() => script("/studio/s3view.js")).then(() => script("/studio/gamedance.js")).then(() => script("/studio/dances.js")).then(() => script("/studio/scene.js"));
    try { await loading; } catch (e) { loading = null; throw e; }
  };
  // (2358) a photo Sim not saved yet is asked about before anything else opens over it
  const photoGone = async () => !window.StudioScene?.state?.open || await window.StudioScene.leavePhoto();
  async function sceneHere(opts = {}) {
    if (!await photoGone()) return;
    try { await sceneScripts(); } catch (e) { return toast(couldnt("open Scene", e.message), true); }
    await window.StudioScene.open(opts);
    if (opts.maker) window.StudioScene.forMaker(opts.maker);   // (from Photo Sims and Make for the game)
  }
  if (IN_WINDOW) {
    // (Studio's own window: its name in the title bar, Scene opened once the neighbourhood is read, what the tracker's
    // window asks for opened here, its size remembered, and the window closed when Scene is)
    const title = () => { if (document.title !== "Studio · Sims 2 Tracker") document.title = "Studio · Sims 2 Tracker"; };
    title();
    new MutationObserver(title).observe(document.querySelector("title") || document.head, {childList: true, subtree: true, characterData: true});
    document.documentElement.classList.add("studio-window");
    const first = askLeft();
    history.replaceState(null, "", "/?studio=1");
    // (what's asked for opens once the neighbourhood is read, on the tracker window's neighbourhood; a request while
    // it's still being read waits its turn rather than being dropped; 1109: several in turn, a photo Sim's or song's box
    // after the rest, so it's the one on top)
    let pending = first.length ? first : [{}], since = Date.now(), busy = false;
    const openAsked = async o => {
      busy = true;
      try {
        if (!await photoGone()) return;
        if (o.hood && o.hood !== current && typeof hoods !== "undefined" && hoods.some(x => x.id === o.hood)) await select(o.hood);
        if (data) await sceneHere(o);
      } finally { busy = false; }
    };
    const go = setInterval(() => {
      if (pending.length && data && !busy) { const o = pending.splice(Math.max(0, pending.findIndex(x => !x.maker)), 1)[0]; since = Date.now(); openAsked(o); }
      else if (pending.length && !data && Date.now() - since > 30000) {
        pending = [];
        toast("Couldn't open Scene: the neighbourhood didn't load. Close this window and try again.", true);
      }
    }, 150);
    addEventListener("message", e => {
      if (e.origin !== location.origin || !e.data || typeof e.data.studioScene !== "object") return;
      if (e.data.studioScene) pending.push(e.data.studioScene);
      since = Date.now();
    });
    addEventListener("hashchange", () => {   // (1084: asked for something else while it was still opening)
      const more = askLeft();
      if (more.length) { pending.push(...more); since = Date.now(); history.replaceState(null, "", "/?studio=1"); }
    });
    // (closed with the window's own X: the scene's copy is kept on the way out, as the tracker's page can't wait)
    addEventListener("pagehide", () => {
      const sc = window.StudioScene;
      if (!sc?.state?.open || !sc.state.scene) return;
      const doc = sc.sceneDoc();
      if (!doc.sims.length && !doc.items.length) return;
      try { fetch("/api/studio/autosave", {method: "POST", keepalive: true, headers: {"Content-Type": "application/json"}, body: JSON.stringify({scene: doc})}).catch(() => {}); } catch {}   // (7.88: the window closing can cut it off; not an error)
    });
    let sizeT = 0;
    addEventListener("resize", () => { clearTimeout(sizeT); sizeT = setTimeout(() => store.set("studioWin", {w: outerWidth, h: outerHeight}), 400); });
    Studio.closed = () => {
      window.close();
      setTimeout(() => { const p = document.querySelector("#studioWait p"); if (p) p.textContent = "Studio is closed. You can close this window."; }, 500);   // (a window the browser won't let a page close)
    };
    // (Faces and Babies from here: in the tracker's window, which comes to the front)
    Studio.elsewhere = (part, opts) => {
      const main = window.opener && !window.opener.closed && window.opener.Studio ? window.opener : null;
      if (!main) return false;
      const go = () => main.Studio.open(part, opts);
      if (main.current !== current && typeof main.select === "function") Promise.resolve(main.select(current)).then(go); else go();   // (the Sims are this neighbourhood's)
      try { main.focus(); } catch {}
      return true;
    };
  }

  // (0.22) Faces and Babies show the open neighbourhood's Sims: a list by the heading opens another (the tracker's
  // own neighbourhood switch, as its side bar does)
  const hoodSel = () => typeof hoods !== "undefined" && hoods.length > 1
    ? `<label class="studio-hood"><span class="sr">Neighbourhood</span><select id="studioHood" title="Show another neighbourhood's Sims">${hoods.map(h => `<option value="${esc(h.id)}"${h.id === current ? " selected" : ""}>${esc(h.name)}</option>`).join("")}</select></label>` : "";
  // (Part 7, round 2) on the heading's own line, beside the short name, so the line under it reads in full at 1024 px
  const putHood = part => {
    $("#studioHood")?.closest("label")?.remove();
    const html = hoodSel(), h = $("#dHead #dName");
    if (!html || !h) return;
    let row = h.parentElement;
    if (!row.classList.contains("d-title-row")) { row = document.createElement("div"); row.className = "d-title-row"; h.replaceWith(row); row.append(h); }
    row.insertAdjacentHTML("beforeend", html);
    const el = $("#studioHood");
    if (el) el.onchange = async () => {
      const id = el.value; el.disabled = true;
      try { await select(id); } catch {}
      if (current === id) return Studio.open(part, {});
      el.disabled = false; el.value = current;   // (it didn't open: the list shows the one that's open)
    };
  };
  const simsAndPets = () => new Map([...simsByGuid(), ...(data.pets || []).map(p => [p.guid, p])]);

  // Faces: Pose in Scene beside Their children, with the Sims shown (pets too: Scene poses them)
  const facesPanel = renderFacesPanel;
  renderFacesPanel = function () {
    facesPanel();
    if (panel?.kind !== "faces") return;   // (an old Their children link went on to Babies)
    putHood("faces");
    const all = simsAndPets(), A = all.get(panel.a || ""), B = panel.b ? all.get(panel.b) : null;
    const family = A && !A.species && A.family_id ? data.sims.filter(x => x.family_id === A.family_id && f3dAble(x)) : [];
    const who = () => (panel.hh && family.length > 1 ? [A, ...family.filter(x => x.guid !== A.guid)] : [A, B]).filter(Boolean);
    if (!A || !$("#facesGo")) return;
    $("#facesGo").insertAdjacentHTML("afterbegin", `<button type="button" class="btn small primary" id="studioToScene" title="Pose ${who().length > 1 ? "them together" : "them"} in Scene">Pose in Scene</button>`);
    $("#studioToScene").onclick = () => Studio.scene({guids: who().map(x => x.guid)});
  };

  let photoList = null, photoAsked = null;   // (0.68) the photo Sims; (B, 11 Dec) old enough ones are listed as parents in Babies
  const PARENT_AGES = /^(Teen|Young Adult|Adult|Elder)$/;
  const photoParents = () => (photoList || []).filter(x => PARENT_AGES.test(x.age || "Adult"));
  // Babies: Pose in Scene on their children in 3D, photo Sims as parents, and the two-neighbourhood hint
  const babyPanel = renderBabyPanel;
  renderBabyPanel = function () {
    babyPanel();
    putHood("babies");
    const sims = simsByGuid(), A = sims.get(panel.a || ""), B = sims.get(panel.b || "");
    if (photoAsked !== panel) {   // (asked again each time Babies opens, so a photo Sim made in Scene meanwhile is listed)
      const asked = photoAsked = panel, ids = l => (l || []).map(x => x.id + x.age).join();
      api("/api/studio/photosims").then(r => {
        const got = r?.sims || [], changed = ids(got) !== ids(photoList);
        photoList = got;
        if (changed && panel === asked && panel?.kind === "baby") renderPanel();
      }).catch(() => { if (photoAsked === asked) photoAsked = null; });
    }
    // (0.22) parents from two neighbourhoods: Scene makes their children (the same roll)
    const across = typeof hoods !== "undefined" && hoods.length > 1;
    if (across && !$("#studioAcross")) $("#dBody")?.insertAdjacentHTML("afterbegin",
      `<p class="hint studio-across" id="studioAcross">For parents from two neighbourhoods, add both in Scene and use Add their possible child there. <button type="button" class="btn link small" id="studioAcrossGo">Pose in Scene</button></p>`);
    $("#studioAcrossGo") && ($("#studioAcrossGo").onclick = () => Studio.scene({}));
    if (photoBabies(sims)) return;
    if (!$("#babyF3d") || !A || !B || A.guid === B.guid || !f3dAble(A) || !f3dAble(B)) return;
    // (step 5) both parents and this roll's child (and twin) in Scene, as Babies has them; any age from there. On the
    // 3D card (Part 7), since it takes this child. (Round 2: a plain button while Show their children in 3D is there,
    // so the card has one main button.)
    $("#babyF3d .f3d-head").insertAdjacentHTML("beforeend", `<button type="button" class="btn small${$("#f3dShow") ? "" : " primary"}" id="studioKidsScene" title="Pose them with this possible child in Scene">Pose in Scene</button>`);
    $("#studioKidsScene").onclick = () => {
      const st = panel.f3d || {}, kid = k => ({a: A.guid, b: B.guid, seed: st.seed || 1, sex: st.sex || (st.style && st.styleSex) || "", style: st.style || "", outfit: st.outfit && st.outfit !== "everyday" ? st.outfit : "",
        oseed: st.oseed || 0, pin: (f3dPinParam(st, A, B) || "").replace(/^-+$/, ""), twins: !!st.twins, firstborn: st.firstborn || "",
        carrier: A.gender === B.gender ? (babyCarrier[[A.guid, B.guid].sort().join()] || "") : "", k});
      Studio.scene({guids: [A.guid, B.guid], kids: [kid("k1"), ...(st.twins && !st.firstborn ? [kid("t1")] : [])]});
    };
  };

  // (B, 11 Dec) a photo Sim as a parent in Babies: listed under My photo Sims in both pickers. The colour chances and
  // face parts need genes from a save, which a photo Sim doesn't have, so the card shows the two of them and opens
  // their possible child in Scene, made the way Scene's Their child makes it (the same route and roll).
  function photoBabies(sims) {
    const list = photoParents(), selA = $("#babyA"), selB = $("#babyB");
    if (!selA || !selB) return false;
    if (photoList) for (const k of ["pa", "pb"]) if (panel[k] && !list.some(x => x.id === panel[k])) panel[k] = "";
    if (list.length) {
      const grp = `<optgroup label="Sims you've made">${list.map(x => `<option value="p${x.id}">${esc(x.name || "A photo Sim")} · made Sim</option>`).join("")}</optgroup>`;
      selA.insertAdjacentHTML("beforeend", grp); selB.insertAdjacentHTML("beforeend", grp);
    }
    const wire = (sel, slot, key) => sel.onchange = e => {
      const v = e.target.value;
      if (v[0] === "p") panel[key] = v.slice(1); else { panel[key] = ""; panel[slot] = v; }
      renderPanel();
    };
    wire(selA, "a", "pa"); wire(selB, "b", "pb");
    if (!panel.pa && !panel.pb) return false;
    // (2392) the couple the tracker picked for itself isn't theirs: no chip is lit for it, one clicked puts both its Sims in
    $("#dBody").querySelectorAll("[data-baby]").forEach(b => { b.classList.remove("on"); b.addEventListener("click", () => { panel.pa = panel.pb = ""; }, true); });
    if (panel.pa) selA.value = "p" + panel.pa;
    if (panel.pb) selB.value = "p" + panel.pb;
    // each side: a photo Sim {photo, id, name, sex} or a Sim from the save
    const side = (key, slot) => panel[key] ? (x => ({photo: true, id: "p" + x.id, name: x.name || "A photo Sim", sex: x.sex}))(list.find(x => x.id === panel[key]))
      : (x => x && {photo: false, id: x.guid, name: fullName(x), first: x.first, sim: x, sex: x.gender === "Male" ? "m" : "f"})(sims.get(panel[slot] || ""));
    const P = side("pa", "a"), Q = side("pb", "b");
    const card = document.createElement("div");
    card.className = "baby-card";
    // (Phase 5, P20) a photo Sim parent can be shared from here
    const who = x => x.photo ? `<div class="parent"><div><b>${esc(x.name)}</b> <span class="tag">Made Sim</span> <button class="btn small subtle" type="button" data-baby-share="${esc(x.id.slice(1))}" title="One file to send to a friend with the tracker" aria-label="Share ${esc(x.name)}">Share…</button><small>Genes from their colours here</small></div></div>`
      : `<div class="parent">${faceHtml(x.sim)}<div><button class="simlink" data-open-sim="${x.id}">${esc(x.name)}</button> ${whereTag(x.sim)}<small>${esc(genesText(x.sim) || "Genes not known")}</small></div></div>`;
    const young = [P, Q].find(x => x && !x.photo && !PARENT_AGES.test(x.sim.age || ""));
    if (!P || !Q || P.id === Q.id) card.innerHTML = `<p class="hint">Choose two different Sims.</p>`;
    else if (young) card.innerHTML = `<div class="parents">${who(P)}<span class="plus">+</span>${who(Q)}</div><p class="hint">${esc(young.first)} is too young to be a parent. Choose a teen or older Sim.</p>`;
    else card.innerHTML = `<div class="parents">${who(P)}<span class="plus">+</span>${who(Q)}</div>`
      + `<section class="f3d-hero" id="babyPhotoF3d" aria-labelledby="babyPhotoH"><h3 id="babyPhotoH">Their children in 3D</h3>`
      + `<p class="lead">A possible child, made from both faces the way the game mixes them, with the made Sim's colours as their genes. It opens in Scene, where Another child rolls again.</p>`
      + `<div class="f3d-bar"><button class="btn primary big" id="babyPhotoScene" type="button">Pose in Scene</button></div>`
      + `<p class="hint">Colour chances, face parts and hidden genes need genes from a save, so they're shown only for two Sims from your neighbourhood.</p></section>`;
    // (Part 7) the save Sims' children in 3D and their warnings go: this card takes their place
    if ($("#babyF3d")) { f3dCloseViews(); $("#babyF3d").remove(); }
    $("#dBody .baby-warn")?.remove();
    $("#dBody").querySelector(".baby-card, :scope > p.hint:not(.studio-across)")?.replaceWith(card);
    if (!$("#dBody").contains(card)) $("#dBody").append(card);
    card.querySelectorAll("[data-open-sim]").forEach(b => b.onclick = () => openPanel({kind: "sim", guid: b.dataset.openSim}));
    card.querySelectorAll("[data-baby-share]").forEach(b => b.onclick = () => Studio.share("photo", [b.dataset.babyShare]));
    $("#babyPhotoScene") && ($("#babyPhotoScene").onclick = () => Studio.scene({
      guids: [P, Q].filter(x => !x.photo).map(x => x.id), photos: [P, Q].filter(x => x.photo).map(x => x.id.slice(1)),
      kids: [{a: P.id, b: Q.id, seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", outfit: "", oseed: 0, pin: "",
              carrier: P.sex === Q.sex && P.sex === "m" ? P.id : "", twins: false, firstborn: "", k: "k1"}]}));
    return true;
  }

  // ---- Pose in Scene on a Sim's page and a household page
  const simPanel = renderSimPanel;
  renderSimPanel = function () {
    simPanel();
    const s = simsByGuid().get(panel?.guid || "");
    if (!s || !f3dAble(s) || panel.kind !== "sim") return;
    $("#dActions").insertAdjacentHTML("afterbegin", `<button class="btn small primary" type="button" data-studio-scene="${s.guid}" title="Pose ${esc(s.first)} in Scene">Pose in Scene</button>`);
    keptStrip(s);
    madeStrip(s);
  };
  // (step 8, G7) pictures from Scene kept with this Sim: shown on their page, with Remove (and Undo); never in the game.
  // The last answer is drawn straight away and asked again only after 15 s: the page is redrawn at each Live reading
  // and each Similar faces step, and the strip blinked and was asked for every 2 s (part 9).
  let keptLast = null, keptGen = 0;   // {key, kept, at}; keptGen: an answer asked for before a change is dropped (Part 9 review)
  const keptForget = () => { keptLast = null; keptGen++; };
  addEventListener("focus", keptForget);   // back from Scene's window, which may have kept a picture
  function keptStrip(s) {
    const body = $("#dBody");
    if (!body) return;
    const key = current + "|" + s.guid, last = keptLast?.key === key ? keptLast : null;
    if (last) keptDraw(s, body, last.kept);
    if (last && Date.now() - last.at < 15000) return;
    const gen = keptGen;
    api(`/api/studio/kept?hood=${encodeURIComponent(current)}&guid=${s.guid}`).then(r => {
      if (gen !== keptGen) return;
      const kept = r?.kept || [], same = last && JSON.stringify(last.kept) === JSON.stringify(kept);
      keptLast = {key, kept, at: Date.now()};
      if (!same) keptDraw(s, body, kept);
    }).catch(() => {});
  }
  function keptDraw(s, body, kept) {
    if (panel?.kind !== "sim" || panel.guid !== s.guid) return;
    $("#studioKept")?.remove();
    if (!kept.length) return;
    body.insertAdjacentHTML("beforeend", `<section class="studio-kept" id="studioKept" aria-label="Studio pictures"><h3>Studio pictures</h3><div class="studio-kept-row">`
      + kept.map(k => `<figure><a href="/api/studio/picture?id=${k.id}" target="_blank" rel="noopener"><img src="/api/studio/picture?id=${k.id}" alt="A Studio picture of ${esc(s.first)}" loading="lazy"></a>`
        + (k.scene ? `<button type="button" class="btn small" data-studio-openscene="${esc(k.scene)}" title="Open the scene this picture came from">Open the scene</button>` : "")
        + `<button type="button" class="btn small" data-studio-unkeep="${esc(k.id)}">Remove</button></figure>`).join("") + `</div></section>`);
    body.querySelectorAll("[data-studio-openscene]").forEach(b => b.onclick = () => Studio.scene({scene: b.dataset.studioOpenscene}));   // (0.34)
    body.querySelectorAll("[data-studio-unkeep]").forEach(b => b.onclick = async () => {
      b.disabled = true;
      try {
        const got = await api("/api/studio/kept/delete", {id: b.dataset.studioUnkeep, guid: s.guid, hood: current});
        if (got?.error) throw new Error(got.error);
        keptForget();
        b.closest("figure")?.remove();
        if (!body.querySelector("#studioKept figure")) $("#studioKept")?.remove();
        toast("Removed from their page", false, 8000, {action: {label: "Undo", run: async () => {
          try { await api("/api/studio/kept/restore", {was: got.was}); keptForget(); if (panel?.guid === s.guid) renderPanel(); }
          catch (e) { toast(couldnt("put the picture back", e.message || "the tracker didn't answer"), true); }
        }}});
      } catch (e) { b.disabled = false; toast(couldnt("remove the picture", e.message || "the tracker didn't answer"), true); }
    });
  }
  // (Phase 5, P10) videos made in the video editor with this Sim in a clip from Scene: beside their Studio pictures,
  // to play, open in the editor, or take off this page (with Undo; the video itself stays). Asked for as the
  // pictures are: the last answer drawn at once, asked again after 15 s.
  let madeLast = null, madeGen = 0;
  const madeForget = () => { madeLast = null; madeGen++; };
  addEventListener("focus", madeForget);   // (back from Scene's window, which may have made one)
  function madeStrip(s) {
    const body = $("#dBody");
    if (!body) return;
    const key = current + "|" + s.guid, last = madeLast?.key === key ? madeLast : null;
    if (last) madeDraw(s, body, last.videos);
    if (last && Date.now() - last.at < 15000) return;
    const gen = madeGen;
    api(`/api/studio/edit/sim?hood=${encodeURIComponent(current)}&guid=${s.guid}`).then(r => {
      if (gen !== madeGen) return;
      const videos = r?.videos || [], same = last && JSON.stringify(last.videos) === JSON.stringify(videos);
      madeLast = {key, videos, at: Date.now()};
      if (!same) madeDraw(s, body, videos);
    }).catch(() => {});
  }
  function madeDraw(s, body, videos) {
    if (panel?.kind !== "sim" || panel.guid !== s.guid) return;
    $("#studioMade")?.remove();
    if (!videos.length) return;
    const html = `<section class="studio-kept" id="studioMade" aria-label="Studio videos"><h3>Studio videos</h3><div class="studio-kept-row">`
      + videos.map(v => `<figure><video src="/api/studio/edit/file?id=${v.id}" preload="metadata" controls aria-label="${esc(v.name || "A video")}"></video><figcaption>${esc(v.name || "A video")}</figcaption>`
        + `<button type="button" class="btn small" data-studio-openvideo="${v.id}" title="Open it in the video editor">Open</button>`
        + `<button type="button" class="btn small" data-studio-unmade="${v.id}" title="Takes it off this page; the video is kept">Remove</button></figure>`).join("") + `</div></section>`;
    const pics = body.querySelector("#studioKept");
    if (pics) pics.insertAdjacentHTML("afterend", html); else body.insertAdjacentHTML("beforeend", html);
    body.querySelectorAll("[data-studio-openvideo]").forEach(b => b.onclick = () => Studio.scene({videos: b.dataset.studioOpenvideo}));
    body.querySelectorAll("[data-studio-unmade]").forEach(b => b.onclick = async () => {
      b.disabled = true;
      try {
        const got = await api("/api/studio/edit/offpage", {id: b.dataset.studioUnmade, guid: s.guid, hood: current});
        if (got?.error) throw new Error(got.error);
        madeForget();
        b.closest("figure")?.remove();
        if (!body.querySelector("#studioMade figure")) $("#studioMade")?.remove();
        toast("Removed from their page", false, 8000, {action: {label: "Undo", run: async () => {
          try { await api("/api/studio/edit/onpage", {was: got.was}); madeForget(); if (panel?.guid === s.guid) renderPanel(); }
          catch (e) { toast(couldnt("put the video back", e.message || "the tracker didn't answer"), true); }
        }}});
      } catch (e) { b.disabled = false; toast(couldnt("remove the video", e.message || "the tracker didn't answer"), true); }
    });
  }
  const familyPanel = renderFamilyPanel;
  renderFamilyPanel = function () {
    familyPanel();
    const f = panel?.kind === "family" && famById(panel.id);
    const who = f ? f.members.map(g => simsByGuid().get(g)).filter(x => x && f3dAble(x)) : [];
    if (!who.length) return;
    $("#dActions").insertAdjacentHTML("afterbegin", `<button class="btn small primary" type="button" data-studio-scene="${who.map(x => x.guid).join(",")}" title="Pose the household together in Scene">Pose in Scene</button>`);
  };
  // (Phase 5, P4) Pose in Scene on the family tree: the people it shows, set out as a family (tallest at the back);
  // on Legacy family, the founder and each generation's heir in a row, founder first, as Add a household's legacy
  // line-up does. Close family leaves out those who died or left; a legacy's heirs who died come as ghosts.
  function legacyWho() {
    const lg = [...legacyAuto()].filter(([, v]) => v.role === "Founder" || v.role === "Heir").sort((a, b) => a[1].gen - b[1].gen);
    return {guids: lg.map(([g]) => simsByGuid().get(g)).filter(s => s && !s.gone && F3D_AGES.includes(s.age)).map(s => s.guid), layout: "row"};
  }
  function treeWho() {
    const sims = simsByGuid();
    const shown = [...new Set([...document.querySelectorAll("#tree [data-node]")].map(n => n.dataset.node))];
    return {guids: shown.map(g => sims.get(g)).filter(s => s && f3dAble(s) && !s.dead && !s.gone).map(s => s.guid).slice(0, 64), layout: "family"};
  }
  const treeSave = document.querySelector("#treePng");
  if (treeSave && !document.querySelector("#treeScene")) {
    treeSave.insertAdjacentHTML("beforebegin", `<button class="btn primary" id="treeScene" type="button" title="Pose the people shown here together in Scene">Pose in Scene</button>`);
    document.querySelector("#treeScene").onclick = () => {
      const w = treeWho();
      if (!w.guids.length) return toast("Nobody here can be posed in Scene.");
      Studio.scene(w);
    };
  }
  // (Part 7: Relationships' "Their babies in 3D" link went: Their children opens Babies, whose 3D is a click away)
  $("#drawer").addEventListener("click", e => {
    const b = e.target.closest("[data-studio-scene]");
    if (b) Studio.scene({guids: b.dataset.studioScene.split(",")});
    if (e.target.closest("[data-legacy-pose]")) { const w = legacyWho(); if (w.guids.length) Studio.scene(w); else toast("Nobody here can be posed in Scene."); }
  });

  // ---- one 3D context for every face on Faces and Babies (R3)
  // A browser keeps about 16 3D pictures at once and takes the oldest away past that; Babies alone can show 14
  // faces next to Scene's view (the 7.81 blank studio). Here every face of a sheet is drawn by the tracker's own
  // f3dView, unchanged, into one shared off-screen 3D canvas and copied to its place on the page, so a sheet costs
  // one 3D context however many faces it has, and each picture is the same, pixel for pixel. Only plain face
  // sheets share (no options, nothing waiting on it being ready); the bigger view and anything else keep their own.
  const realView = window.f3dView;
  // SH.cur: the shared canvas now in use, {canvas, gl, restored: each of its faces' "given back" handlers, dead}
  const SH = Studio.sheets = {realView, cur: null, views: new Set(), drop: 0,
    get gl() { return SH.cur?.gl || null; }, get canvas() { return SH.cur?.canvas || null; }};
  const sharedGl = () => {
    clearTimeout(SH.drop);
    if (SH.cur && !SH.cur.dead) return SH.cur;
    const c = document.createElement("canvas");
    c.width = 264; c.height = 320;
    // (the same settings as f3dView's own, so the pictures match)
    const cur = {canvas: c, gl: c.getContext("webgl", {antialias: true, alpha: false, preserveDrawingBuffer: true}), restored: new Set(), dead: false, wait: 0};
    if (!cur.gl) return null;
    // Lost: asked back once for all its faces (they keep their last picture meanwhile), and not counted against
    // the few revivals a minute f3dView allows (Scene's own view may need one); still lost a moment later, the
    // next sheet gets a new canvas. Given back: every face on this canvas puts its programs and parts back.
    c.addEventListener("webglcontextlost", e => {
      e.preventDefault();
      clearTimeout(cur.wait);
      cur.wait = setTimeout(() => { if (cur.gl.isContextLost()) cur.dead = true; }, F3D_DEAD_WAIT);
    });
    c.addEventListener("webglcontextrestored", e => { clearTimeout(cur.wait); cur.dead = false; for (const fn of [...cur.restored]) fn(e); });
    SH.cur = cur;
    return cur;
  };
  const MADE = {createBuffer: "deleteBuffer", createTexture: "deleteTexture", createProgram: "deleteProgram", createShader: "deleteShader"};
  const share = (canvas, stage, ref) => {
    const cur = sharedGl(), c2 = canvas.getContext("2d");
    if (!cur || !c2) return realView(canvas, stage, ref);
    const gl = cur.gl;
    let w = 264, h = 320, prog = null, closed = false, onRestored = null;
    const made = [], fns = new Map(), nothing = () => null;
    // the shared context as this face's view sees it: what it makes is noted (freed when it closes), the program
    // it last chose is put back before it draws, and losing the context on close only closes this face. Once closed
    // it does nothing and says it's lost, so a texture arriving late is never put on the card (f3dView checks).
    const glp = new Proxy(gl, {get(t, k) {
      if (closed) return k === "isContextLost" ? () => true : typeof t[k] === "function" ? nothing : t[k];
      if (fns.has(k)) return fns.get(k);
      const v = t[k];
      if (typeof v !== "function") return v;
      let fn = v.bind(t);
      if (MADE[k]) fn = (...a) => { const o = v.apply(t, a); if (o) made.push([MADE[k], o]); return o; };
      else if (k === "useProgram") fn = p => { prog = p; t.useProgram(p); };
      else if (k === "getExtension") fn = name => name === "WEBGL_lose_context" ? {loseContext() {}, restoreContext() {}} : t.getExtension(name);
      fns.set(k, fn);
      return fn;
    }});
    const fake = {
      get width() { return w; }, set width(v) { w = v; },
      get height() { return h; }, set height(v) { h = v; },
      get clientWidth() { return canvas.clientWidth; }, get clientHeight() { return canvas.clientHeight; },
      getContext: () => glp,
      // (its "lost" handler isn't kept: the canvas asks for the context back for all its faces, above)
      // (what it made before the reset went with the old context: only what it makes again is freed later)
      addEventListener: (type, fn) => { if (type === "webglcontextrestored") { onRestored = e => { made.length = 0; fn(e); }; cur.restored.add(onRestored); } },
      replaceWith: (...a) => canvas.replaceWith(...a)};
    const view = realView(fake, stage, ref);
    if (!view) return null;
    canvas.width = w; canvas.height = h;
    const draw = view.draw, close = view.close;
    view.draw = function (...a) {
      if (closed || gl.isContextLost()) return;
      if (cur.canvas.width !== w || cur.canvas.height !== h) { cur.canvas.width = w; cur.canvas.height = h; }
      if (prog) gl.useProgram(prog);
      draw.apply(view, a);
      c2.clearRect(0, 0, w, h); c2.drawImage(cur.canvas, 0, 0);
    };
    view.close = function () {
      if (closed) return;
      close.apply(view);
      closed = true;
      SH.views.delete(view);
      if (onRestored) cur.restored.delete(onRestored);
      if (!gl.isContextLost()) for (const [del, o] of made) gl[del](o);
      made.length = 0;
      // the shared context itself goes a little after its last face (a sheet closes all its faces, then makes new ones)
      if (!SH.views.size) SH.drop = setTimeout(() => {
        if (SH.views.size || SH.cur !== cur) return;
        gl.getExtension("WEBGL_lose_context")?.loseContext();
        SH.cur = null;
      }, 30000);
    };
    view.shared = true;
    SH.views.add(view);
    view.draw(view.yaw, view.tilt, view.zoom, view.lift);
    return view;
  };
  window.f3dView = function (canvas, stage, ref = null, onReady = null, opts = {}) {
    if (onReady || Object.keys(opts || {}).length || !canvas?.getContext) return realView(canvas, stage, ref, onReady, opts);
    return share(canvas, stage, ref);
  };

  // ---- the family tour: Scene after Faces and Babies
  const famTour = TOURS.family?.steps, famAt = famTour ? famTour.findIndex(s => s.title === "More") : -1;
  if (famAt >= 0 && !famTour.some(s => s.at === "#sceneBtn"))
    famTour.splice(famAt + 1, 0, {at: "#sceneBtn", title: "Scene", text: "Pose Sims together with the game's furniture, lots and animations, and save pictures. <b>Pose in Scene</b> on Faces, Babies and a Sim's page brings them in. Sims you've made are listed in <b>Sim maker</b>."});
  if (famAt >= 0 && !famTour.some(s => s.at === "#videosBtn"))   // (1.07)
    famTour.splice(famTour.findIndex(s => s.at === "#sceneBtn") + 1, 0, {at: "#videosBtn", title: "Videos", text: "Put Scene clips, music videos, pictures, titles and music together, and save one video. In Scene, <b>Save picture or video</b> then <b>Add to my video</b> makes a clip."});

  api("/api/studio/info").then(r => {
    Studio.version = r.version;
    if (r.version && r.version !== PAGE_VERSION)
      toast("Studio was updated while it was open: close the tracker and start it again, or videos and photos may not open.", true);
  }).catch(() => {});
  if (panel?.kind === "faces" || panel?.kind === "baby") renderPanel();   // (already open when this arrived)
  syncRail();
})();
