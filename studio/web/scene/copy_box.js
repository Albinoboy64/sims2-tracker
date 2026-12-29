  // ---------------------------------------------------------------- Copy a dance or a move (plan 630 and 631, 8.64)
  // One box in three steps, each with one main button: the video (Find the people), who's dancing (Make the copy) and
  // a preview (Add to the scene, or Discard). A photo has the first two: Use the pose. The preview's player and the
  // fixes are in copy_preview.js.
  const TRIM_WHOLE = 40;   // (s: in a longer video the strip shows the stretch round the part, and a bar where that is)
  const NO_ONE = "No one was found in that part of the video. It may be too dark, out of focus or too far away there. Try a part where a whole person shows clearly, or click on the person with Pick who to follow.";
  const seenWords = x => x >= 0.97 ? "Followed all the way through" : x >= 0.85 ? "Followed nearly all the way" : x >= 0.5 ? "Followed for most of it" : x >= 0.3 ? "Followed for less than half of it" : "Followed for a short while";   // (1115: how much of it they could be told apart for, not how long they're there)
  const hardToSee = tr => !tr.helper && tr.clear !== undefined && tr.clear < tr.seen / 3;   // (902, 946: clearly there for under a third of the time they're there at all, not of the whole part)
  const thereWords = tr => seenWords(tr.seen) + (hardToSee(tr) ? ", and hard to make out" : "");
  const lengthWords = s => s < 60 ? `${s.toFixed(1)} s` : `${Math.floor(s / 60)} min ${Math.floor(s % 60)} s`;
  // two closer looks at someone (detailPass) put together: the hands from one, the face from the other; either may be null
  const HAND_KEYS = ["l", "r", "lSeen", "rSeen", "lPalm", "rPalm"], FACE_KEYS = ["face", "head", "headSeen"];
  const detailWith = (h, f) => {
    if (!h && !f) return null;
    const out = (h || f).map((_, k) => {
      const row = {l: null, r: null, face: null};
      for (const [D, keys] of [[h, HAND_KEYS], [f, FACE_KEYS]]) if (D?.[k]) for (const q of keys) if (D[k][q] !== undefined) row[q] = D[k][q];
      return row;
    });
    out.handsSeen = h?.handsSeen ?? null; out.faceSeen = f?.faceSeen ?? null;
    return out;
  };
  // restore (0.29): people found before, shown again as they were left: found in the background, or the box was closed
  function motionDialog(i, restore = null) {
    if (restore && restore === MV.bgDone) MV.bgDone = null;
    mvStop();
    if (!restore && MV.bgDone) { restore = MV.bgDone; MV.bgDone = null; }   // (0.29: shown when it's opened again, however it's opened)
    if (restore) hint();
    const token = MV.token = {}, mine = () => MV.token === token;   // (a fetch or search from a dialog closed since is dropped)
    const people = () => S.actors.map((a, k) => [k, a]).filter(([, a]) => a.sk && !isPet(a));
    dialog("Copy a dance or a move",
      `<ol class="sc-cpsteps" id="scMvSteps" hidden></ol>`
      + `<div id="scMvStart" class="sc-cp-start"><button type="button" class="btn primary" id="scMvFile">Choose a video or photo…</button><p class="hint">Or drop one here. It's only looked at on this PC.</p>`
      + `<div class="sc-mvlink">${field("Or a link to a video file", `<input type="url" id="scMvUrl" maxlength="2000" placeholder="https://…/dance.mp4">`)}<button type="button" class="btn small" id="scMvGet">Get it</button></div>`
      + hintMore("A photo gives each Sim the pose of the person you choose.", "Sites such as YouTube don't allow downloading their videos; if you have the video file, choose it.") + `<div id="scMvStartSay" role="status"></div></div>`
      + `<input type="file" id="scMvFileIn" accept="video/mp4, video/webm, video/quicktime, .mp4, .webm, .mov, .m4v, image/jpeg, image/png, image/webp, .jpg, .jpeg, .png, .webp, .avi, .wmv, .mkv" hidden>`
      + `<div id="scMvBody" class="sc-cp" data-step="1" hidden><div class="sc-cp-left"><div class="sc-cp-name"><p id="scMvName"></p><button type="button" class="btn small" id="scMvOther">Choose another…</button></div>`
      + `<div class="sc-cp-panes" id="scMvPanes"></div><div class="sc-mvrow sc-pickbar" id="scMvPickBar" hidden></div><p class="hint" id="scMvClick" hidden></p><div id="scMvPlayer" hidden></div></div>`
      + `<div class="sc-cp-set"><div id="scMvSet"></div><div id="scMvWho" hidden></div><div id="scMvChoose" hidden></div></div></div>`
      + `<div class="sc-cp-end" id="scMvEnd" hidden><button type="button" class="btn" id="scMvBack">Back</button><p class="hint" id="scMvProg" role="status"></p>`
      + `<button type="button" class="btn" id="scMvBg" hidden>Keep going in the background</button><button type="button" class="btn" id="scMvDiscard">Discard</button>`
      + `<button type="button" class="btn primary" id="scMvFind">Find the people</button><button type="button" class="btn primary" id="scMvMake">Make the copy</button><button type="button" class="btn primary" id="scMvUse">Add to the scene</button></div>`, box => {
      box.classList.add("sc-cpdlg");
      const $b = s => box.querySelector(s), body = $b("#scMvBody"), fin = $b("#scMvFileIn"), prog = $b("#scMvProg");
      let name = "", tracks = null, from = 0, step = 1 / MOTION_FPS, trim = null, cuts = [], cutsDone = false, frames = null, isPhoto = false, at = 0, long = 0;
      let srcFile = null, srcId = "";   // (0.32: the video for the capture helper: the file chosen, or the tracker's copy of a fetched one)
      let cutSpans = [], cutsFound = false;   // (0.32: parts already looked through for cuts, when the whole video wasn't; 0.51: whether it all was)
      let pins = [], pickMode = null, helperReady = false, helperKnown = false;   // (0.52: the clicks on people)
      // (foundAs: what the people were found with; findPace: seconds a frame; looked: each person's closer look, kept so
      // Back and the preview's ticks don't look again; raws: the movements made, by the choices they were made with)
      let foundAs = "", findPace = 0.4, looked = new Map(), sits = new Map(), round = new Map(), picks = [], raws = new Map(), player = null, finals = null, workN = 0, stripV = null, stripN = 0, letGo = false;
      // the choices, remembered from one copy to the next
      const C = {hands: store.get("scMvHands", true), face: store.get("scCopyFace", true), game: store.get("scMvGame", false), cam: store.get("scMvCam", false), light: store.get("scMvLight", false), orbit: false,
        helper: store.get("scMvHelper", true)};   // (635: the capture helper first where it's set up: it was better or level on every clip measured, by far on the hardest)
      const remember = () => { store.set("scMvHands", C.hands); store.set("scCopyFace", C.face); store.set("scMvGame", C.game); store.set("scMvCam", C.cam); store.set("scMvLight", C.light); store.set("scMvHelper", C.helper); };
      let fixAll = fixStart(), smoothWas = null;   // (smoothWas: the smoothing to go back to after Move like a Sims 2 animation)
      const rememberAll = () => { remember(); fixKeep(smoothWas !== null && !fixAll.smooth ? {...fixAll, smooth: smoothWas} : fixAll); };
      const fixOf = new Map(), fixFor = j => fixOf.get(j) || fixAll;   // (fixOf: a Sim's own fixes, where they were set apart)
      api("/api/studio/helper").then(r => { helperReady = !!r.ready; helperKnown = true; how(); }).catch(() => {});
      // (635) how they're found. The capture helper follows those picked, or as many of the clearest as there are Sims to copy them
      const byHelper = () => helperReady && !isPhoto && C.helper, helperMost = () => Math.max(1, Math.min(6, people().length));
      const how = () => {
        const b = $b("#scMvHelpBox"), on = byHelper(), photo = $b("#scMvPhotoSay");
        if (photo) photo.hidden = !helperReady;
        if (!b) return;
        $b("#scMvHelpNone").hidden = !helperKnown || helperReady;
        b.hidden = !helperReady; $b("#scMvStillRow").hidden = !on;
        for (const r of b.querySelectorAll("[name=scMvHow]")) r.checked = (r.value === "helper") === on;
        $b("#scMvFollow").textContent = on ? `The clearest ${helperMost() > 1 ? helperMost() + " people" : "person"} in view ${helperMost() > 1 ? "are" : "is"} followed. In a crowd, click the ones you want first.` : "Everyone in view is looked for, up to 6 people. In a crowd, click the ones you want first.";
      };
      const fmt = x => x.toFixed(1) + " s", nameOf = j => act(j)?.sim?.first || simRec(j)?.name || "The Sim", names = () => picks.map(([, j]) => nameOf(j));
      const vid = () => $b("#scMvVid"), pic = () => $b("#scMvVid, #scMvImg"), busy = () => !!MV.job && !MV.job.bg && !MV.job.off;
      const wait = t => { if (prog.isConnected) waitText(prog, t); }, said = t => { if (prog.isConnected) prog.textContent = t; };
      const busyWith = on => {   // (while it looks at the video, only Discard, × and Keep going in the background answer)
        box.classList.toggle("sc-cp-busy", on);
        for (const el of box.querySelectorAll(".sc-cp-set input, .sc-cp-set select, .sc-cp-set button, .sc-cp-end .btn, #scMvOther, #scMvPlayer button, #scMvPlayer input")) {
          if (el.id === "scMvBg" || el.id === "scMvDiscard") continue;
          if (on && !el.disabled) { el.disabled = true; el.dataset.cpHeld = "1"; }
          else if (!on && el.dataset.cpHeld) { el.disabled = false; delete el.dataset.cpHeld; }
        }
      };
      const go = n => {
        const was = at, v = vid();
        if (was === 3 && n !== 3) endPreview();
        if (n !== 1 && pickMode) { pickMode = null; $b("#scMvPickBar").hidden = true; }
        at = n; body.dataset.step = n; body.hidden = $b("#scMvEnd").hidden = $b("#scMvSteps").hidden = !n; $b("#scMvStart").hidden = !!n;
        $b("#scMvSteps").innerHTML = (isPhoto ? ["The photo", "Who's in it"] : ["The video", "Who's dancing", "Preview"])
          .map((t, k) => `<li class="${k + 1 === n ? "on" : ""}"${k + 1 === n ? ` aria-current="step" tabindex="-1"` : ""}><b aria-hidden="true">${k + 1}</b>${t}</li>`).join("");
        $b("#scMvSet").hidden = n !== 1; $b("#scMvWho").hidden = $b("#scMvClick").hidden = n !== 2; $b("#scMvChoose").hidden = $b("#scMvPlayer").hidden = n !== 3; $b(".sc-cp-name").hidden = n === 3;
        $b("#scMvFind").hidden = n !== 1; $b("#scMvMake").hidden = n !== 2 || isPhoto; $b("#scMvUse").hidden = !(n === 3 || (n === 2 && isPhoto));
        $b("#scMvUse").textContent = isPhoto ? "Use the pose" : "Add to the scene"; $b("#scMvUse").disabled = n === 3;
        $b("#scMvBack").hidden = n < 2; $b("#scMvDiscard").hidden = n !== 3;
        if (v) { v.controls = n !== 3; if (n !== 3) { v.playbackRate = 1; v.style.cssText = ""; } }
        if (n === 1) how();
        if (n === 2) takes();
        if (n !== was) { said(""); if (was) $b("#scMvSteps .on")?.focus({preventScroll: true}); }
        if (pic()) dots(pic());
      };
      const endPreview = () => { player?.end(); player = finals = null; workN++; $b("#scMvSimBox")?.toggleAttribute("hidden", true); $b("#scMvTag")?.toggleAttribute("hidden", true); };
      const endStrip = () => { stripN++; if (stripV) { stripV.removeAttribute("src"); stripV.load(); stripV = null; } };
      // the box closing (mvStop): the preview and the strip's copy of the video let go, and people already found kept for next time
      MV.end = () => {
        endPreview(); endStrip();
        if (letGo || isPhoto || !tracks?.length || !S.open || MV.used) return;
        if (MV.bgDone) URL.revokeObjectURL(MV.bgDone.url);
        MV.bgDone = {url: MV.url, name, trim: {from: trim.from, to: trim.to}, cuts: cuts.slice(), speed: step * MOTION_FPS, from, step, n: tracks[0].f.length, frames, tracks, looked, sits, round, srcFile, srcId, foundAs, findPace, pins: pins.map(p => ({...p})), fix: fixAll, smoothWas, gave: new Map([...box.querySelectorAll("[data-mv-who]")].map(s2 => [+s2.dataset.mvWho, s2.value === "" ? -1 : +s2.value]))};
        MV.used = true;   // (its video stays open)
        rememberAll(); setTimeout(hint);
      };
      const panes = html => { $b("#scMvPanes").innerHTML = `<div class="sc-cp-pane sc-mvview" id="scMvPane"><b class="sc-cp-tag" id="scMvTag" hidden>The video</b>${html}<canvas id="scMvDots" aria-hidden="true"></canvas></div><div class="sc-cp-pane sc-cp-sims" id="scMvSimBox" hidden></div>`; };
      const fresh = nm => {   // (another video or photo: what the last one had goes)
        if (MV.url && !MV.used) URL.revokeObjectURL(MV.url);
        if (MV.job && !MV.job.bg) { MV.job.off = true; MV.job = null; }   // (0.30: a search still running on the last one stops)
        if (MV.cutJob) MV.cutJob.off = true;   // (0.29: the last video's cuts, and its search for them, go with it)
        endPreview(); endStrip(); box.onkeydown = null;   // (the last video's I, O and C keys)
        document.querySelectorAll('#toast [data-one="cutshort"]').forEach(el => el.remove());   // (2232: said of the last one)
        MV.url = ""; MV.used = false; MV.cutJob = null; name = nm; tracks = null; trim = null; cuts = []; cutsDone = false; frames = null; cutSpans = []; cutsFound = false; pins = []; pickMode = null;
        foundAs = ""; looked = new Map(); raws = new Map(); picks = []; fixAll = fixStart(); smoothWas = null; fixOf.clear(); busyWith(false); said("");
        $b("#scMvPickBar").hidden = $b("#scMvBg").hidden = true; $b("#scMvPickBar").dataset.key = ""; $b("#scMvName").innerHTML = `<b>${esc(nm)}</b>`; $b("#scMvWho").innerHTML = $b("#scMvChoose").innerHTML = "";
      };
      // (2055) whether a file starts as one of the kinds of video there are does: MP4 and MOV, WebM and MKV, AVI, Ogg, MPEG, WMV, FLV
      // (a transport stream's G comes again every 188 bytes, or 192 with 4 before the first: one G by itself is only a letter)
      const filmLike = b => { const s = String.fromCharCode(...b); return /^....(ftyp|moov|mdat|wide|free|skip|pnot)/s.test(s) || /^(\x1aE\xdf\xa3|RIFF|OggS|\0\0\x01|0&\xb2u|FLV)/.test(s) || (s[0] === "G" && s[188] === "G") || (s[4] === "G" && s[196] === "G"); };
      // (2132) whether an MP4 or MOV stops before its last part does: each part says how long it is
      const cutShort = async file => {
        for (let at2 = 0, k = 0; at2 + 8 <= file.size && k < 64; k++) {
          const h = new DataView(await file.slice(at2, at2 + 16).arrayBuffer());
          if (!k && h.getUint32(4) !== 0x66747970) return false;   // (it starts with "ftyp", or it isn't one)
          let size = h.getUint32(0); if (size === 1 && h.byteLength >= 16) size = Number(h.getBigUint64(8));
          if (size < 8) return false;   // (0: it goes on to the end of the file)
          if ((at2 += size) > file.size) return true;
        }
        return false;
      };
      const open = (url, nm, back = null) => {
        if (!mine()) { URL.revokeObjectURL(url); return; }
        fresh(nm); isPhoto = false; MV.url = url;
        if (back?.fix) { fixAll = back.fix; smoothWas = back.smoothWas; }   // (the same copy, carried on with: as it was left)
        if (back) { pins = (back.pins || []).map(p => ({...p})); srcFile = back.srcFile || null; srcId = back.srcId || ""; }
        panes(`<video id="scMvVid" muted playsinline controls preload="auto"></video>`);
        $b("#scMvSet").innerHTML = `<p class="hint">Opening the video…</p>`; go(1); $b("#scMvFind").disabled = true;
        const v = vid();
        const cant = (why2, instead = "Try it saved as an MP4 (H.264).") => {
          trim = null; $b("#scMvFind").disabled = true;   // (one that stops after it opened: its settings are gone, so there's nothing to look through)
          const can = srcFile && window.StudioConvert?.could(srcFile), from2 = srcFile;   // (8.47)
          $b("#scMvSet").innerHTML = `<p class="err">Couldn't open that video: ${stopped(why2)} ${can ? "Windows can make a copy this window reads." : instead}</p>` + (can ? `<button type="button" class="btn small" id="scMvConvert">Convert it…</button>` : "");
          if (can) $b("#scMvConvert").onclick = async () => { const g = await window.StudioConvert.offer(from2, `It can't be opened as it is: ${why2}.`); if (g && mine()) openFile(g); };
        };
        v.onerror = async () => {
          if (!v.getAttribute("src") || vid() !== v) return;
          const b = srcFile ? new Uint8Array(await srcFile.slice(0, 200).arrayBuffer().catch(() => new ArrayBuffer(0))) : null;
          if (!mine() || vid() !== v) return;   // (another one chosen meanwhile)
          if (b && !filmLike(b)) { srcFile = null; return cant("it isn't a video file", "Choose an MP4, MOV or WebM."); }   // (2055)
          cant(v.error?.code === 4 ? "its format can't be played here (often HEVC, from a phone)" : "it couldn't be read");
        };
        v.onloadedmetadata = () => {
          if (!v.videoWidth) return cant("its picture couldn't be read, only its sound (often an HEVC video)");
          $b("#scMvFind").disabled = false; settings(v, back);
          // (2132) one cut short opens as if whole, and the Sim stood still from where its pictures end
          if (srcFile && !back) cutShort(srcFile).then(x => { if (x && mine() && vid() === v) toast("This video is cut short, so its last pictures are missing. Try copying or saving it again.", true, 0, {one: "cutshort", of: nm}); }, () => {});
        };
        let prevT = 0;
        v.ontimeupdate = () => {   // (it loops between the ends of the part when playing crosses the end, not when it's moved past it)
          if (at === 3) return;   // (the preview keeps its own time)
          const cur = v.currentTime;
          if (!v.paused && trim && prevT <= trim.to && cur > trim.to && cur - prevT < 1) v.currentTime = trim.from;
          prevT = v.currentTime; dots(v); if (trim) trim.head();
        };
        v.onseeked = () => { if (at === 3) return; dots(v); if (trim) trim.head(); };
        v.src = url;
      };
      // (0.30) a photo: the people in it found as in a two-frame video that stands still, and each chosen Sim takes
      // their pose (Use the pose; one step of Undo)
      const openPhoto = async (file, nm) => {
        if (!mine()) return;
        fresh(nm); isPhoto = true; cutsDone = true; from = 0; step = 1 / MOTION_FPS; srcFile = null; srcId = "";
        panes(`<canvas id="scMvImg" role="img" aria-label="The photo"></canvas>`);
        $b("#scMvSet").innerHTML = `<p class="hint">Opening the photo…</p>`; go(1); $b("#scMvFind").disabled = true;
        const img = $b("#scMvImg");
        let bm;
        try { bm = await createImageBitmap(file); }   // (drawn straight from the file: the page's own pictures only come from the tracker)
        catch { if (mine() && img.isConnected) $b("#scMvSet").innerHTML = `<p class="err">Couldn't open that photo: ${esc(Studio.badPicture(file))}</p>`; return; }
        if (!mine() || !img.isConnected) return bm.close();
        const k = Math.min(1, 2048 / Math.max(bm.width, bm.height));   // (a very big photo drawn at most 2048 across)
        img.width = img.videoWidth = Math.round(bm.width * k); img.height = img.videoHeight = Math.round(bm.height * k);
        img.getContext("2d").drawImage(bm, 0, 0, img.width, img.height); bm.close();
        $b("#scMvSet").innerHTML = `<h4>Whose pose to copy</h4><p class="hint">Everyone in the photo is looked for, up to 6 people. Next you choose which Sim takes whose pose.</p><p class="hint" id="scMvPhotoSay" hidden>The capture helper needs a video, so photos are always read in this window.</p>`;
        how(); $b("#scMvFind").disabled = false; dots(img);
      };
      // ---- step 1: the part to copy, who to follow, cuts and speed
      // the part: two handles on a strip of frames and a playhead; the part itself, or the bar under a long video,
      // moves it along; Set start and Set end from where the video is; I and O keys; the arrows a tenth of a second (Shift: a second)
      const settings = (v, back = null) => {
        const dur = long = Math.max(0.2, isFinite(v.duration) ? v.duration : MOTION_MAX);   // (a recording whose length isn't written in it: up to 30 s)
        $b("#scMvName").innerHTML = `<b>${esc(name)}</b>, ${lengthWords(dur)}`;
        $b("#scMvSet").innerHTML = `<h4>The part to copy</h4><div class="sc-trim" role="group" aria-label="The part of the video to copy"><canvas id="scMvStrip" aria-hidden="true"></canvas><i id="scTrimSpan" title="Drag to move the part along"></i><i id="scTrimHead" aria-hidden="true"></i>`
          + `<input type="range" id="scTrimA" data-no-number step="0.05" aria-label="Start of the part to copy"><input type="range" id="scTrimB" data-no-number step="0.05" aria-label="End of the part to copy"></div>`
          + (dur > TRIM_WHOLE ? `<input type="range" class="sc-trimat" id="scTrimAt" data-no-number min="0" step="0.1" aria-label="Where in the video the part is" title="Move the part along the video">` : "")
          + `<output id="scTrimSay" aria-live="polite"></output><div class="sc-mvrow sc-trimrow"><button type="button" class="btn small" id="scTrimIn" title="Start the part here (I)">Set start here</button><button type="button" class="btn small" id="scTrimOut" title="End the part here (O)">Set end here</button><p class="hint" id="scTrimMax"></p></div>`
          + `<h4>Who to follow</h4><p class="hint" id="scMvFollow"></p><div class="hint sc-hintmore" id="scMvHelpNone" hidden><details class="sc-moreabout"><summary>More about this</summary><p>There's a more accurate way, the capture helper. It's free, but set up by hand: it needs an NVIDIA graphics card, about 16 GB of space and three free sign-ups, and is for personal use only. <button type="button" class="btn link small" data-studio-guide="capture-helper">Setting up the capture helper</button></p></details></div><div class="sc-tools"><button type="button" class="btn small" id="scMvPick" title="Click the person to follow in each shot">Pick who to follow…</button></div>`
          + `<div id="scMvHelpBox" role="radiogroup" aria-labelledby="scMvHowHead" hidden><h4 id="scMvHowHead">How to find them</h4><label class="sc-check"><input type="radio" name="scMvHow" value="helper" aria-describedby="scMvHowH"> With the capture helper</label><p class="hint sc-howsay" id="scMvHowH">Usually the most accurate, most of all when someone turns or moves towards or away from the camera. A minute or two, longer for several people.</p>`
          + `<label class="sc-check"><input type="radio" name="scMvHow" value="page" aria-describedby="scMvHowP"> In this window</label><p class="hint sc-howsay" id="scMvHowP">Quicker, and it can copy the camera's moves.</p><label class="sc-check" id="scMvStillRow"><input type="checkbox" id="scMvStill" checked> The camera stays still</label></div>`
          // (8.37, item 31) the usual choices shown; cuts and speed under More choices
          + fold("mvcuts", "More choices: cuts and speed", `<div class="sc-mvrow sc-trimrow"><output id="scMvCutSay" aria-live="polite">Looking for cuts…</output><button type="button" class="btn small" id="scCutAdd" title="Mark a cut where the video is (C)">Add a cut here</button></div><div class="sc-cutlist" id="scMvCutList"></div>`
          + field("Speed", `<select id="scMvSpeed">${SPEEDS.map(([k, t]) => `<option value="${k}"${k === (back?.speed ?? 1) ? " selected" : ""}>${t}</option>`).join("")}</select>`), false);
        how(); $b("#scMvHelpBox").onchange = e => { if (e.target.name === "scMvHow") { C.helper = e.target.value === "helper"; how(); } };
        const A = $b("#scTrimA"), B = $b("#scTrimB"), At = $b("#scTrimAt"), span = $b("#scTrimSpan"), bar = $b(".sc-trim");
        let trimSaid = null;   // (1202: "The part is shorter now", gone at the next change to it)
        const show = () => {
          trimSaid?.remove(); trimSaid = null;
          const [w0, w1] = trim.win, pc = t => Math.max(0, Math.min(100, 100 * (t - w0) / (w1 - w0))), len = trim.to - trim.from;
          span.style.left = pc(trim.from) + "%"; span.style.width = (pc(trim.to) - pc(trim.from)) + "%";
          for (const R of [A, B]) { R.min = w0; R.max = w1; }
          A.value = trim.from; B.value = trim.to;
          if (At) { At.max = Math.max(0.1, dur - len); At.value = trim.from; At.style.setProperty("--part", Math.max(4, 100 * len / dur) + "%"); At.setAttribute("aria-valuetext", "From " + fmt(trim.from)); }
          $b("#scTrimSay").textContent = `From ${fmt(trim.from)} to ${fmt(trim.to)} (${fmt(len)})`;
          $b("#scTrimMax").textContent = len / (+$b("#scMvSpeed").value || 1) > MOTION_MAX + 0.05 ? `Only the first ${MOTION_MAX} seconds of it are copied.` : `Up to ${MOTION_MAX} seconds.`;
          A.setAttribute("aria-valuetext", "Start " + fmt(trim.from)); B.setAttribute("aria-valuetext", "End " + fmt(trim.to));
          if (cutsDone || cuts.length) showCuts();   // (0.29: the part's own cuts listed)
          trim.head();
        };
        trim = {from: back?.trim.from ?? 0, to: back?.trim.to ?? Math.min(dur, 10), dur, win: [0, dur],
          head: () => { const h = $b("#scTrimHead"), x = (v.currentTime - trim.win[0]) / (trim.win[1] - trim.win[0]); if (h) { h.style.left = (100 * x) + "%"; h.hidden = x < 0 || x > 1; } }};
        // the stretch the strip shows: all of a short video, or the part of a long one with some either side
        const around = () => {
          if (dur <= TRIM_WHOLE) { show(); return stopsNow(); }
          const w = Math.min(dur, Math.max(20, 2.2 * (trim.to - trim.from))), a = Math.max(0, Math.min(dur - w, (trim.from + trim.to - w) / 2)), was = trim.shown?.[0] ?? -1, wasW = trim.shown ? trim.shown[1] - was : 0;
          trim.win = [a, a + w]; show(); stopsNow();
          if (Math.abs(a - was) > 0.05 || Math.abs(w - wasW) > 0.05) strip(v);
        };
        const set = (which, t) => {
          t = Math.max(0, Math.min(dur, t));
          if (which === "from") trim.from = Math.min(t, trim.to - 0.2); else trim.to = Math.max(t, trim.from + 0.2);
          show();
        };
        const mark = which => {   // (Set start here past the part's end, or Set end here before its start: 1152, the part goes there as long as it was; 1207: or as near as leaves no part to speak of)
          const t = v.currentTime, len = trim.to - trim.from, was = trim.from, room = which === "from" ? dur - t : t;
          if (which === "from" ? t < trim.to - 0.25 : t > trim.from + 0.25) {
            set(which, t); around();   // (1279: a scrap of a part is said to be one, and how to mend it)
            if (len >= 1 && trim.to - trim.from < 1) trimSaid = toast(`The part is only ${(trim.to - trim.from).toFixed(1)} seconds long now. Set its ${which === "from" ? "end later" : "start earlier"} to make it longer.`, false, 0, {one: "trim"});
            return;
          }
          if (room < Math.min(1, len)) { trim.from = which === "from" ? dur - len : 0; trim.to = trim.from + len; }   // (1158: under a second left there: against the video's end, as long as it was)
          else if (which === "from") { trim.to = Math.min(dur, t + len); trim.from = Math.min(t, trim.to - 0.2); }
          else { trim.from = Math.max(0, t - len); trim.to = Math.max(t, trim.from + 0.2); }
          around();
          // (1175: it starts, or ends, where it was put, as the button says; what doesn't fit between there and the video's end is said)
          if (room < Math.min(1, len) && Math.abs(trim.from - was) < 0.15) trimSaid = toast(`There's under a second of the video ${which === "from" ? "after" : "before"} there, so the part stays as it was.`, false, 0, {one: "trim"});
          else if (trim.to - trim.from < len - 0.05) trimSaid = toast(which === "from" ? "The part is shorter now: the video ends there." : "The part is shorter now: the video starts there.", false, 0, {one: "trim"});
        };
        const along = t => {   // (the part moved, as long as it was)
          const len = trim.to - trim.from, w = trim.win[1] - trim.win[0];
          trim.from = Math.max(0, Math.min(dur - len, t)); trim.to = trim.from + len;
          if (trim.from < trim.win[0]) trim.win = [trim.from, trim.from + w];
          if (trim.to > trim.win[1]) trim.win = [trim.to - w, trim.to];
          show(); v.currentTime = trim.from;
        };
        const front = R => { A.style.zIndex = R === A ? 2 : 1; B.style.zIndex = R === A ? 1 : 2; };
        A.oninput = () => { set("from", +A.value); v.currentTime = trim.from; front(A); };
        B.oninput = () => { set("to", +B.value); v.currentTime = trim.to; front(B); };
        A.onchange = B.onchange = around;
        if (At) { At.oninput = () => along(+At.value); At.onchange = around; }
        let drag = null;
        span.onpointerdown = e => { drag = {x: e.clientX, from: trim.from, per: (trim.win[1] - trim.win[0]) / Math.max(1, bar.clientWidth)}; span.setPointerCapture(e.pointerId); e.preventDefault(); };
        span.onpointermove = e => { if (drag) along(drag.from + (e.clientX - drag.x) * drag.per); };
        span.onpointerup = span.onpointercancel = () => { if (drag) { drag = null; around(); } };
        $b("#scTrimIn").onclick = () => mark("from");
        $b("#scTrimOut").onclick = () => mark("to");
        $b("#scMvSpeed").onchange = show;
        box.onkeydown = e => {   // (I and O, as video editors have them; not while typing in a box)
          if (at !== 1 || busy() || (/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) && e.target.type !== "range")) return;
          if (e.ctrlKey || e.metaKey || e.altKey) return;   // (Ctrl+C copies)
          const k = e.key.toLowerCase();
          if (k === "i") { mark("from"); e.preventDefault(); }
          if (k === "o") { mark("to"); e.preventDefault(); }
          if (k === "c") { addCut(v.currentTime); e.preventDefault(); }
        };
        for (const R of [A, B]) R.addEventListener("keydown", e => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const d = (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 1 : 0.1);
          if (R === A) { set("from", trim.from + d); v.currentTime = trim.from; } else { set("to", trim.to + d); v.currentTime = trim.to; }
          around();
        });
        around(); if (dur <= TRIM_WHOLE) strip(v);
        if (trim.from >= (trim.win[0] + trim.win[1]) / 2) front(A);
        $b("#scMvPick").onclick = () => startPick(v, "shots");
        // (0.29) the cuts: looked for at once, in the background, from a copy of the video of their own; added and
        // taken away by hand too
        $b("#scCutAdd").onclick = () => addCut(v.currentTime);
        $b("#scMvCutList").onclick = e => {
          const goTo = e.target.closest("[data-cut-go]"), x = e.target.closest("[data-cut-x]");
          if (goTo) v.currentTime = cuts[+goTo.dataset.cutGo];
          if (x) { cuts.splice(+x.dataset.cutX, 1); cutsChanged(); }
        };
        if (back) { cuts = back.cuts.slice(); cutsDone = true; showCuts(); }
        else {
          const cj = MV.cutJob = {off: false, tick: (k, all) => { const o = $b("#scMvCutSay"); if (o && !cutsDone) waitText(o, `Looking for cuts: ${Math.round(100 * k / all)}%`); }};
          const ours = () => !cj.off && MV.cutJob === cj && mine();
          cj.done = findCuts(MV.url, 0, dur, cj, srcFile || (srcId ? `/api/studio/video?id=${srcId}` : null)).then(got => {
            if (!got || !ours()) return;
            cuts = [...new Set([...cuts, ...got])].sort((x, y) => x - y); cutsDone = true; cutsFound = true; cutsChanged();
          }).catch(() => { if (ours()) { cutsDone = true; showCuts("Couldn't look for cuts: the video didn't open a second time. Try again, or add them with Add a cut here."); } });
        }
        if (back?.frames || back?.tracks) {
          from = back.from; step = back.step; findPace = back.findPace || findPace;
          if (back.looked) looked = back.looked;
          if (back.sits) sits = back.sits;
          if (back.round) round = back.round;
          foundAs = back.foundAs || foundKey();
          if (!showPeople(back.frames, back.n, back.tracks || null, back.gave)) foundAs = "";
        }
      };
      const showCuts = msg => {
        const say = $b("#scMvCutSay"), list = $b("#scMvCutList"), bar = $b(".sc-trim");
        if (!say || !list || !bar) return;
        bar.querySelectorAll(".sc-cut").forEach(el => el.remove());
        for (const c of cuts) {
          if (c < trim.win[0] || c > trim.win[1]) continue;
          const t = document.createElement("i"); t.className = "sc-cut"; t.style.left = (100 * (c - trim.win[0]) / (trim.win[1] - trim.win[0])) + "%"; t.setAttribute("aria-hidden", "true"); bar.appendChild(t);
        }
        // (the part being used lists its own cuts; the rest are marked on the strip, which a music video can have a
        // hundred of)
        const inPart = cuts.map((c, k) => [c, k]).filter(([c]) => c > trim.from && c < trim.to), cutsWord = n2 => n2 === 1 ? "1 cut" : `${n2} cuts`;
        const partly = !cutsDone && cutSpans.length;   // (only parts looked through, not the whole video)
        say.textContent = msg || (!cutsDone && !partly && !cuts.length ? "Looking for cuts…" : !cuts.length ? (partly ? "No cuts found in this part." : "No cuts found.")
          : `${partly ? `${cutsWord(inPart.length)} in this part` : `${cutsWord(cuts.length)} in the video${cuts.length > inPart.length ? `, ${inPart.length} in this part` : ""}`}: each shot is followed on its own, and people are told apart across cuts by how they look.`);
        list.innerHTML = inPart.map(([c, k]) => `<span class="sc-chip"><button type="button" class="btn link small" data-cut-go="${k}" title="Go to this cut">${fmt(c)}</button><button type="button" class="btn link small" data-cut-x="${k}" title="Remove this cut" aria-label="Remove the cut at ${fmt(c)}">×</button></span>`).join("");
      };
      const addCut = t => {
        t = Math.round(t * 100) / 100;   // (where the video is, to a hundredth: the first frame of the new shot)
        if (cuts.some(c => Math.abs(c - t) < 0.15)) return;
        cuts.push(t); cuts.sort((x, y) => x - y); cutsChanged();
      };
      const cutsChanged = () => {
        showCuts();
        stopsNow();   // (0.52: the cuts came in while picking)
        if (tracks && at === 1 && !MV.job && foundAs !== foundKey()) said("The cuts changed: find the people again to use them.");
      };
      // (a strip of frames under the handles, from a second copy of the video so the one shown isn't moved)
      const strip = async v => {
        const me = ++stripN, cv = $b("#scMvStrip");
        if (!cv) return;
        const n = 8, w = cv.width = 600, h = cv.height = 56, cw = w / n, [w0, w1] = trim.shown = [...trim.win], g = cv.getContext("2d");
        if (!stripV) {
          stripV = document.createElement("video");
          stripV.muted = true; stripV.preload = "auto"; stripV.src = v.currentSrc || v.src;
          const s = stripV; s.ready = new Promise((ok, no) => { s.onloadeddata = ok; s.onerror = no; setTimeout(no, 8000); }); s.ready.catch(() => {});
        }
        const src = stripV;
        try { await src.ready; } catch { return; }
        for (let k = 0; k < n; k++) {
          if (me !== stripN || !cv.isConnected) return;
          await seekTo(src, w0 + (k + 0.5) * (w1 - w0) / n);
          if (me !== stripN || !cv.isConnected) return;
          const sw = src.videoWidth, sh = src.videoHeight, sc = Math.max(cw / sw, h / sh);
          g.save(); g.beginPath(); g.rect(k * cw, 0, cw, h); g.clip(); g.drawImage(src, k * cw + (cw - sw * sc) / 2, (h - sh * sc) / 2, sw * sc, sh * sc); g.restore();
        }
      };
      // the part as it's looked through, up to 30 seconds of movement
      const partOf = dur => {
        const f0 = isPhoto ? 0 : Math.max(0, Math.min(dur, trim?.from || 0)), speed = isPhoto ? 1 : +$b("#scMvSpeed").value || 1;
        let to = Math.max(f0, Math.min(dur, trim?.to ?? dur));
        if ((to - f0) / speed > MOTION_MAX) to = f0 + MOTION_MAX * speed;
        return {f0, to, speed};
      };
      const lookedForCuts = (a, b) => cutsFound || cutSpans.some(([p, q]) => p <= a && q >= b);
      const foundKey = () => JSON.stringify([trim?.from, trim?.to, $b("#scMvSpeed")?.value, cuts.filter(c => trim && c > trim.from && c < trim.to), pins, ...(byHelper() ? ["helper", !!$b("#scMvStill")?.checked, helperMost()] : [])]);
      const clipKey = () => srcFile ? [srcFile.name, srcFile.size, srcFile.lastModified].join("|") : srcId || MV.url;
      const find = async (v, dur) => {
        if (tracks?.length && !isPhoto && foundAs === foundKey()) return go(2);   // (back from there with nothing changed: they're found already)
        const {f0, to, speed} = partOf(dur);
        step = speed / MOTION_FPS; from = f0;
        const n = isPhoto ? 2 : Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor((to - f0) / step + 1e-6) + 1));
        if (MV.job) MV.job.off = true;
        endPick(v); busyWith(true); v.pause?.(); tracks = null; foundAs = "";
        // (0.29) the cuts found first, so the search uses them all; (0.32) a search of the whole video still going is
        // stopped and just this part looked through, which is quick
        if (!cutsDone && !lookedForCuts(f0, to)) {
          if (MV.cutJob) { MV.cutJob.off = true; MV.cutJob = null; }
          wait("Looking for cuts in this part…");
          const url0 = MV.url;
          const got = await findCuts(MV.url, f0, to, {off: false}, srcFile || (srcId ? `/api/studio/video?id=${srcId}` : null)).catch(() => null);
          if (!mine() || MV.url !== url0 || !v.isConnected) return;   // (0.74: another video was chosen meanwhile: this search is for the old one)
          if (got) { cuts = [...new Set([...cuts, ...got])].sort((x, y) => x - y); cutSpans.push([f0, to]); showCuts(); }
          else showCuts("Couldn't look for cuts in this part: the video didn't open a second time. Try again, or add them with Add a cut here.");
        }
        // (0.29) the cuts inside the part, as frame numbers
        const usedCuts = cuts.slice(), cutFrames = usedCuts.filter(c => c > f0 && c < to).map(c => Math.ceil((c - f0) / step - 1e-6)).filter(k => k > 0 && k < n), key = foundKey();
        const job = MV.job = {off: false, url: MV.url, tick: (k, all) => {
          job.going = true;   // (0.74: the model started; a failure after this is a frame that couldn't be read)
          const t = `Finding the people: ${Math.round(100 * k / all)}%`;
          if (job.off) return;
          if (!job.bg) wait(t); else { MV.bgProg = `${t} (in the background)`; hint(); }
        }};
        const bgBtn = $b("#scMvBg");
        wait("Getting the pose model ready (the first time takes a few seconds)…");
        if (!MV.bgJob && !isPhoto) {   // (0.29: the box can be closed while it looks; a message says when the people are found. One at a time.)
          bgBtn.hidden = false;
          bgBtn.onclick = () => { job.bg = true; job.name = name; MV.bgJob = job; closeDialog(); toast("Still finding the people: a message will say when they're found."); };
        }
        // (0.58: each click on the frame it was made on. 0.52 moved a click made in a shot's first 0.4 s onto the shot's
        // first frame, but that's often a dark or blurred frame with no one on it, and following already runs back from a
        // click to the shot's start: on Vroom Vroom, keeping the click where it was put the Sim 0.159 torso lengths from a
        // second body finder against 0.179 moved)
        const pinK = t => { const x = (t - f0) / step, k = Math.max(0, Math.min(n - 1, Math.round(x))); return cutFrames.includes(k) && x < k - 1e-6 ? k - 1 : k; };   // (a click before a cut stays in its own shot)
        const partPins = pins.filter(p => p.t >= f0 - 0.05 && p.t <= to + 0.05).map(p => ({who: p.who, k: pinK(p.t), x: p.x, y: p.y})), t0 = performance.now();
        // (1072) the same part of the same video, found already: the same people again, at once. (A copy of what was found: later steps write on it)
        const same = isPhoto ? "" : JSON.stringify([clipKey(), f0, step, n, cutFrames, lookedForCuts(f0, to), partPins]), had = same && (MV.found ||= []).find(x => x.key === same);
        let got;
        try {
          got = had ? structuredClone(had.frames) : await bodyPoints(v, f0, n, step, job, cutFrames, lookedForCuts(f0, to), partPins);
          if (same && got && !had) { MV.found.unshift({key: same, frames: structuredClone(got)}); MV.found.length = Math.min(2, MV.found.length); }
        }
        catch (e) {
          console.warn("pose model:", e);
          const why = job.going ? `a frame of the ${isPhoto ? "photo" : "video"} couldn't be read` : "the pose model didn't start";
          if (job.bg) { if (MV.bgJob === job) MV.bgJob = null; MV.bgProg = ""; hint(); URL.revokeObjectURL(job.url); toast(couldnt("find the people", why), true); return; }
          if (MV.job === job && mine()) { MV.job = null; busyWith(false); bgBtn.hidden = true; said(couldnt("find the people", why)); }
          return;
        }
        if (job.bg) {   // (found in the background: kept until it's shown)
          if (MV.bgJob === job) MV.bgJob = null;
          MV.bgProg = ""; hint();
          if (!got || job.off || !S.open) { URL.revokeObjectURL(job.url); return; }
          if (MV.bgDone) URL.revokeObjectURL(MV.bgDone.url);
          const saved = MV.bgDone = {url: job.url, name, trim: {from: trim.from, to: trim.to}, cuts: usedCuts, speed, from: f0, step, n, frames: got, srcFile, srcId, foundAs: key, findPace, pins: pins.map(p => ({...p}))};
          hint();
          toast(`Found the people in ${name || "the video"}.`, false, 0, {keep: true, action: {label: "Show", run: () => { if (MV.bgDone !== saved || !S.open) return; motionDialog(i, saved); }}});
          return;
        }
        if (!got || MV.job !== job || !mine()) return;
        MV.job = null; busyWith(false); bgBtn.hidden = true; if (!had) findPace = (performance.now() - t0) / 1000 / n; looked = new Map();
        if (showPeople(got, n)) foundAs = key;
        else if (same) MV.found = MV.found.filter(x => x.key !== same);   // (1111: no one found: Find the people looks again)
      };
      // (0.32) the capture helper: GVHMR on this PC's graphics card fits a body to each person in the part being used,
      // more accurate than the page's own look, above all in depth. Its answer becomes the people.
      const helperFind = async (v, dur) => {
        if (tracks?.length && foundAs === foundKey()) return go(2);   // (back from there with nothing changed)
        const {f0, to, speed} = partOf(dur), still = !!$b("#scMvStill")?.checked, job = MV.job = {off: false}, key = foundKey();
        endPick(v); busyWith(true); v.pause(); tracks = null; foundAs = "";
        const done = msg => { if (MV.job === job) MV.job = null; if (mine() && !job.off) { busyWith(false); said(msg || ""); } };
        try {
          if (!srcId) {   // (the file chosen, to the tracker in pieces of about 3 MB)
            if (!srcFile) return done("Couldn't use the capture helper: it needs the video file. Choose it again.");
            const id = await sendVideo(srcFile, pct => { wait(`Giving the video to the capture helper: ${pct}%`); }, () => job.off || !mine());
            if (!id) return done();
            srcId = id;
          }
          let st;
          // (0.53) who to follow: the clicks on people in this part, and the part's cuts
          const hp = pins.filter(p => p.t >= f0 - 0.05 && p.t <= to + 0.05).map(p => ({who: p.who, t: Math.max(0, Math.min(to - f0, Math.round((p.t - f0) * 1000) / 1000)), x: p.x, y: p.y}));
          const hc = cuts.filter(c => c > f0 && c < to).map(c => Math.round((c - f0) * 1000) / 1000);
          try { st = await api("/api/studio/helper/start", {id: srcId, from: Math.round(f0 * 1000) / 1000, length: Math.round((to - f0) * 1000) / 1000, still, ...(C.hands ? {} : {hands: false}), ...(hc.length ? {cuts: hc} : {}), ...(hp.length ? {picks: hp} : {most: helperMost()})}); }
          catch (e) { if (srcFile && /isn't there any more/.test(e.message || "")) srcId = ""; throw e; }   // (the tracker no longer keeps it: sent again next time)
          let res;   // (the box closed, or another search began: the helper stops too)
          try { res = await helperWait(st.job, () => !job.off && mine(), s2 => { wait(`The capture helper: ${s2.progress}%, ${s2.what}`); }); }
          catch (e) { if (e.helper) return done(e.message === "no one was found" ? NO_ONE : `Couldn't use the capture helper: ${lc(e.message).replace(/\.$/, "")}. Try again, or choose In this window.`); throw e; }
          if (!res || job.off || !mine()) return done();
          // (its frames, one per frame of the video, read at Studio's own rate and speed)
          step = speed / MOTION_FPS; from = f0;
          const n = Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor((to - f0) / step + 1e-6) + 1));
          const inPart = new Set(cuts.filter(c => c > f0 && c < f0 + (n - 1) * step).map(c => Math.ceil((c - f0) / step - 1e-6)).filter(k => k > 0 && k < n));   // (0.51: the cuts in its part, as frames)
          const them = helperTracks(res, n, step, still).map(t => ({...t, aspect: v.videoWidth / v.videoHeight, cuts: inPart})), lost = res.alone ? 0 : new Set(hp.map(p => p.who)).size - them.length;
          done(them.length ? "" : NO_ONE); looked = new Map();
          if (!them.length || !showPeople(null, n, them)) return;
          foundAs = key;
          if (res.alone) toast("The capture helper could follow only one person this time. For the others, look again, or choose In this window.", true, 0, {noDetails: true});
          if (hp.length && lost > 0) toast(`${lost === 1 ? "One of the people" : lost + " of the people"} you picked couldn't be found. To add them, go back and click them again, nearer their middle.`);
        } catch (e) {
          done(`Couldn't use the capture helper: ${lc(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try again, or choose In this window.`);
        }
      };
      // ---- step 2: who was found, and which Sim copies each
      // (0.52) where a picked person went missing for more than 0.4 s inside a shot, or jumped further than a person
      // moves: the moments to check (seconds into the video), twelve at most
      const clickAt = (t, who) => pins.filter(p => p.who === who && Math.abs(p.t - t) < 0.15).sort((a, b) => Math.abs(a.t - t) - Math.abs(b.t - t))[0];
      const unsureMoments = () => {
        const out = [], N = tracks?.[0]?.f.length || 0, gapMin = Math.round(0.4 * MOTION_FPS), cut = [...(frames?.cuts || [])];   // (0.4 s of the movement: frames are MOTION_FPS a second of it)
        for (const m of frames?.missed || []) if (clickAt(from + m.k * step, m.who)) out.push({t: from + m.k * step, who: m.who, missed: true});   // (clicked, but no one found there; not once that click's gone)
        const helper = !!tracks?.[0]?.helper;
        for (const m of frames?.doubts || []) if (tracks.some(t => t.pick === m.who) && (helper || !m.lost)) out.push({t: from + (m.k + 3) * step, who: m.who});   // (29 Dec: perhaps someone else after a cut, by how they look; just after it. The window's lost ones are found below)
        const torso = p => Math.max(0.02, Math.hypot((p.img[11][0] + p.img[12][0]) / 2 - hipOf(p)[0], (p.img[11][1] + p.img[12][1]) / 2 - hipOf(p)[1]));
        const bounds = [0, ...cut.filter(c => c > 0 && c < N).sort((x, y) => x - y), N];
        for (const tr of helper ? [] : tracks || []) {
          if (tr.pick === undefined) continue;
          for (let s = 0; s + 1 < bounds.length; s++) {   // (shot by shot)
            const a = bounds[s], b = bounds[s + 1];
            let last = -1, any = false, seen = 0;
            const asked = [...(frames?.doubts || []).filter(m => !m.lost), ...(frames?.missed || [])].some(m => m.who === tr.pick && m.k >= a && m.k < b);   // (2308: whether they're who's here is asked already, just after the cut; or where a click found no one)
            for (let f = a; f < b; f++) seen += !!tr.f[f];
            if (b - a > gapMin && seen <= gapMin && 2 * seen < b - a) { if (!asked) out.push({t: from + Math.round((a + b) / 2) * step, who: tr.pick}); continue; }   // (hardly there, or not at all: one moment, not one either side of a stray frame)
            for (let f = a; f < b; f++) {
              const p = tr.f[f];
              if (!p) continue;
              if (!any && !asked && f - a > gapMin) out.push({t: from + (f - gapMin) * step, who: tr.pick});   // (found late in the shot: asked just before, as further back they may not have come in yet; 2316)
              any = true;
              if (last >= 0 && f - last > gapMin) out.push({t: from + Math.round((last + f) / 2) * step, who: tr.pick});   // (missing in between)
              else if (last >= 0 && f - last <= 2 && Math.hypot(hipOf(p)[0] - hipOf(tr.f[last])[0], hipOf(p)[1] - hipOf(tr.f[last])[1]) > 1.2 * Math.max(torso(p), torso(tr.f[last]))) out.push({t: from + f * step, who: tr.pick});   // (a jump: someone else?)
              last = f;
            }
            if (any && b - last > gapMin) out.push({t: from + Math.round((last + b) / 2) * step, who: tr.pick});   // (lost before the shot ends)
          }
        }
        const blank = t => { const f = Math.round((t - from) / step); return Array.isArray(frames?.[f]) && !frames[f].length; };   // (no one at all there: a black frame, nothing to click)
        const seen = new Set();
        return out.map(m => ({...m, t: Math.round(m.t * 100) / 100})).sort((a, b) => a.t - b.t)
          .filter(m => { const key = m.t + "|" + m.who; if (seen.has(key)) return false; seen.add(key); return m.missed || !pins.some(p => p.who === m.who && Math.abs(p.t - m.t) < 0.3) && !blank(m.t); }).slice(0, 12);   // (2315: a click that found no one hasn't answered its own question)
      };
      const cutsIn = () => [...(frames?.cuts || [])].filter(c => c > 0 && c < (tracks?.[0]?.f.length || 0)).sort((x, y) => x - y);
      const unsureCuts = () => cutsIn().filter(c => !tracks.some(t => t.pick !== undefined) && (frames.doubts || []).some(d => !d.lost && Math.abs(d.k - c) <= 2));   // (29 Dec: nobody picked, and someone may be someone else after it; not for people who only left)
      // (1535, 1576) who sits or stands, and who copies whom, as the player last chose for this clip: they were forgotten when the people were found again
      const simTag = j => { const r = simRec(j); return r ? `${r.guid}@${r.age || ""}` : ""; };
      const keepChoices = () => {
        box.querySelectorAll("[data-mv-who]").forEach(s2 => { const r = $b(`[data-round-photo="${s2.dataset.mvWho}"]`); if (r) r.closest("label").hidden = s2.value === ""; });   // (2226: a photo's "Turn person 2 round", for those used)
        if (isPhoto || !tracks?.length) return;
        const who = new Map([...box.querySelectorAll("[data-mv-who]")].map(s2 => [+s2.dataset.mvWho, s2.value === "" ? "" : simTag(+s2.value)]));
        MV.chosen = {clip: clipKey(), by: simTag(i), at: whereabouts(tracks, f => from + f * step), sits: tracks.map(t => sits.get(t) || ""), round: tracks.map(t => round.get(t) || null), who: tracks.map((_, k) => who.get(k))};
      };
      // the same again for the people found now: their sitting, and (returned) the Sims, where the box is open for the same one
      const lastChoices = () => {
        const c = MV.chosen;
        if (isPhoto || c?.clip !== clipKey()) return null;
        const slot = sameOnes(whereabouts(tracks, f => from + f * step), c.at), gave = new Map(), all = people().map(([j]) => j);
        for (const [z, a] of slot) {
          if (c.sits[a]) sits.set(tracks[z], c.sits[a]);
          if (c.round?.[a]) round.set(tracks[z], c.round[a]);
          const j = c.who[a] === "" ? -1 : c.who[a] ? all.find(q => simTag(q) === c.who[a]) : undefined;
          if (c.by === simTag(i) && j !== undefined) gave.set(z, j);
        }
        return gave.size ? gave : null;
      };
      // got: the frames looked through; given: the people already told apart (the capture helper's, or as they were
      // left). True when there's someone to show
      const showPeople = (got, n, given = null, gave = null) => {
        const v = pic(), helper = !!given?.[0]?.helper;
        raws = new Map();
        if (helper) {   // (0.32: the capture helper's people; no frames of the page's own)
          frames = Object.assign([], {doubts: given.flatMap((t, k) => (t.doubts || []).map(d => ({...d, who: t.pick ?? k}))), cuts: given[0].cuts || new Set(), cutsKnown: lookedForCuts(from, from + (n - 1) * step), vw: v.videoWidth, vh: v.videoHeight});
          MV.frames = null; tracks = given;
        } else {
          frames = got;
          MV.frames = frames;   // (kept for the page checks and for looking into a video that went wrong)
          tracks = given || (isPhoto ? follow(frames) : clearOnes(follow(frames)));   // (902: not someone the model was never sure of)
          if (!given && !isPhoto) {   // (1072)
            const at = f => from + f * step;
            if (MV.numbers?.clip === clipKey() && !tracks.some(t => t.pick !== undefined)) tracks = asNumbered(tracks, MV.numbers.at, at);
            if (tracks.length) MV.numbers = {clip: clipKey(), at: whereabouts(tracks, at)};
          }
          if (!given) tracks.forEach(t => { t.aspect = frames.vw / frames.vh; t.cuts = frames.cuts; t.stillCamera = stillCamera(frames, t); });   // (0.29: for anchoring the points to the picture, and each shot on its own; 0.31: whether the camera stood still)
        }
        if (!tracks.length) { said(isPhoto ? "No one was found in the photo. It may be too dark, out of focus or too far away. Try one where a whole person shows clearly."
          : NO_ONE); tracks = null; return false; }
        C.orbit = C.orbitGuess = !helper && !isPhoto && (() => { try { return orbitLikely(frames, tracks[0].f, motionFrom(act(i) || people()[0]?.[1], cleanTrack(tracks[0]), true, false, true)); } catch { return false; } })();
        gave ||= lastChoices();
        const who = people(), unsure = unsureMoments(), odd = unsureCuts(), leadK = Math.max(0, tracks.findIndex(t => t.pick !== undefined));   // (0.52: the first person picked gets this Sim)
        // (the Sim it was opened for to the first person; the others to who's left, in order)
        const taken = [...gave?.values() || []], rest = who.map(([j]) => j).filter(j => j !== i && !taken.includes(j)), give = tracks.map((_, k) => gave?.has(k) ? (who.some(([j]) => j === gave.get(k)) ? gave.get(k) : -1) : k === leadK && !taken.includes(i) && who.some(([j]) => j === i) ? i : rest.shift() ?? -1);
        const row = k => { const tr = tracks[k]; return `<label class="sc-cp-who"><b style="background:${PERSON_COLOURS[k % PERSON_COLOURS.length]}" aria-hidden="true">${k + 1}</b><span>Person ${k + 1}${tr.pick !== undefined ? " (picked)" : ""}${isPhoto ? "" : `<small data-mv-seen="${k}">${thereWords(tr)}</small>`}</span>`
          + `<select data-mv-who="${k}"><option value="">Not used</option>${who.map(([j, a]) => `<option value="${j}"${j === give[k] ? " selected" : ""}>${esc(a.rec.name || "A Sim")}</option>`).join("")}</select></label>`; };
        const all = tracks.map((_, k) => k), brief = k => !isPhoto && tracks[k].seen < 0.5 && tracks[k].pick === undefined && give[k] < 0, main = all.filter(k => !brief(k)), few = main.length ? all.filter(brief) : [];
        $b("#scMvWho").innerHTML = `<h4>${tracks.length > 1 ? `${tracks.length} people found` : "One person found"}</h4>`
          + (unsure.length ? `<div class="sc-mvrow"><p class="hint">${unsure.every(m => m.missed) ? `No one was found where you clicked${unsure.length === 1 ? "" : `, at ${unsure.length} moments`}.` : `Not sure of ${unsure.length === 1 ? "one moment" : unsure.length + " moments"} for the people you picked.`}</p><button type="button" class="btn small" id="scMvUnsure">Check them</button></div>` : "")
          + (tracks.length > 1 && !isPhoto && cutsIn().length ? `<div class="sc-mvrow"><p class="hint">${!odd.length ? `The picture cuts ${cutsIn().length === 1 ? "once" : cutsIn().length + " times"} here, and two people's numbers can change places at a cut.` : `Not sure who's who after ${cutsIn().length === 1 ? "the cut" : odd.length === cutsIn().length ? `any of the ${odd.length} cuts` : `${odd.length === 1 ? "one" : odd.length} of the ${cutsIn().length} cuts`} here.`}</p><button type="button" class="btn small" id="scMvNextCut">See ${(odd.length || cutsIn().length) === 1 ? "it" : "the next one"}</button></div>` : "")   // (812)
          + (main.length ? main : all).map(row).join("")
          + (few.length ? `<details class="sc-more"><summary>${few.length} more, followed for less than half of it</summary>${few.map(row).join("")}</details>` : "")
          // (0.29) the backup when the numbers still jump from one person to another: swapped from where it happens
          + (tracks.length > 1 && !isPhoto ? `<details class="sc-more"><summary>Did two people swap numbers partway?</summary><p class="hint">Stop the video where it happens and swap them. The swap runs from that moment to the next cut, or to the end.</p>`
            + `<div class="sc-mvrow sc-swaprow">${field("Swap", `<select id="scSwA">${tracks.map((_, k) => `<option value="${k}">Person ${k + 1}</option>`).join("")}</select>`)}${field("with", `<select id="scSwB">${tracks.map((_, k) => `<option value="${k}"${k === 1 ? " selected" : ""}>Person ${k + 1}</option>`).join("")}</select>`)}<button type="button" class="btn small" id="scSwap">Swap from here</button></div></details>` : "")
          + `<h4>Look closely at</h4><label class="sc-check"><input type="checkbox" id="scMvHands"${C.hands ? " checked" : ""}> Their hands</label><label class="sc-check"><input type="checkbox" id="scMvFace"${C.face ? " checked" : ""}> Their face</label>`
          + (isPhoto ? `<label class="sc-check"><input type="checkbox" id="scMvFeet"${fixAll.carry ? " checked" : ""}> Keep feet on the floor</label>` + (frames?.light?.some(Boolean) ? `<label class="sc-check"><input type="checkbox" id="scMvLight"${C.light ? " checked" : ""}> Copy the lighting</label>` : "")
            // (2131) a photo has no preview, so it's asked here
            + tracks.map((t, k) => `<label class="sc-check"${give[k] < 0 ? " hidden" : ""} title="For someone facing the wrong way, or whose knees bend backwards"><input type="checkbox" data-round-photo="${k}"${round.has(t) ? " checked" : ""}> Turn ${tracks.length > 1 ? `person ${k + 1}` : "them"} round</label>`).join("") : `<p class="hint" id="scMvTakes"></p>`);
        box.querySelectorAll("[data-round-photo]").forEach(c => { c.onchange = () => { if (c.checked) round.set(tracks[+c.dataset.roundPhoto], {all: true}); else round.delete(tracks[+c.dataset.roundPhoto]); }; });
        $b("#scMvClick").textContent = tracks.length > 1 ? `Click someone on the ${isPhoto ? "photo" : "video"} to give them to ${act(i)?.sim?.first || "this Sim"}.` : "";
        for (const [id, k] of [["#scMvHands", "hands"], ["#scMvFace", "face"], ["#scMvLight", "light"]]) { const el = $b(id); if (el) el.onchange = () => { C[k] = el.checked; takes(); }; }
        if ($b("#scMvFeet")) $b("#scMvFeet").onchange = e => { fixAll = {...fixAll, carry: e.target.checked}; };
        box.querySelectorAll("[data-mv-who]").forEach(s2 => { s2.onchange = () => { takes(); keepChoices(); }; });
        const un = $b("#scMvUnsure");
        if (un) un.onclick = () => { go(1); startPick(v, "unsure", unsure.map(m => m.t), unsure.map(m => m.who), unsure.map(m => m.missed && clickAt(m.t, m.who))); if (pickMode) toast("Click them at each moment, or press Next or Done where they aren't there. Then Find the people again."); };
        const nc = $b("#scMvNextCut");
        if (nc) nc.onclick = () => { const at = odd.length ? odd : cutsIn(), now = (v.currentTime - from) / step; v.pause(); v.currentTime = from + ((at.find(c => c > now + 0.3) ?? at[0]) + 0.4) * step; };   // (on the new shot's first frame, so Swap from here takes it too: 2310; round to the first again; 2318: one a frame on is next too)
        const sw = $b("#scSwap");
        if (sw) sw.onclick = () => {
          const a = +$b("#scSwA").value, b = +$b("#scSwB").value, N = tracks[0].f.length, f = Math.round((v.currentTime - from) / step);
          if (a === b) return toast("Choose two different people to swap.", true);
          if (f < 0 || f >= N) return toast("Go to the moment in the chosen part where they swap, then try again.", true);
          const end = [...(frames.cuts || [])].filter(c => c > f).sort((x, y) => x - y)[0] ?? N, T = tracks;
          swapPeople(a, b, f, end, v);
          toast(`Swapped ${a + 1} and ${b + 1} from ${fmt(v.currentTime)}.`, false, 8000, {action: {label: "Undo", run: () => { if (mine() && tracks === T && at === 2) swapPeople(a, b, f, end, v); }}});
        };
        go(2);
        if (!isPhoto) v.currentTime = from;
        return true;
      };
      const pickedNow = () => [...box.querySelectorAll("[data-mv-who]")].map(s2 => [+s2.dataset.mvWho, s2.value === "" ? -1 : +s2.value]).filter(([, j]) => j >= 0 && act(j)?.sk).sort((x, y) => x[0] - y[0]);
      // how long the closer look should take here: this PC's own pace at finding the people, by how much each look costs against it
      // (814: said 45 seconds, took 66: times how much longer the last ones took than the sums say, 1.45 to begin with)
      const paceBy = () => { const x = store.get("scMvPace", 1.45); return x >= 0.7 && x <= 4 ? x : 1.45; };
      // (948: the second look, in frames found at the pace above: a doubtful one costs about one; most of those past where they were last seen are given up on early)
      const again = k => { const sf = suspectFrames(tracks[k], frames.vw, frames.vh, step); return 0.05 * tracks[k].f.length + (sf?.todo || []).reduce((t, f) => t + (sf.why[f] === "tail" ? 0.35 : 1), 0); };
      // (985: the share of the hands still to be looked for: those the capture helper read are ready)
      const handsLeft = k => { const h = tracks[k].hands; return h ? h.reduce((t, x) => t + !x?.l + !x?.r, 0) / Math.max(1, 2 * h.length) : 1; };
      const takesFor = ks => paceBy() * ks.reduce((t, k) => { const L = looked.get(tracks[k]); return t + (L || tracks[k].helper || !frames?.vw ? 0 : findPace * again(k)) + tracks[0].f.length * findPace * ((C.hands && !L?.hands ? 0.3 * handsLeft(k) : 0) + (C.face && !L?.face ? 0.23 : 0)); }, 0);
      const takes = () => {
        const el = $b("#scMvTakes");
        if (!el || !tracks) return;
        const s = takesFor(pickedNow().map(x => x[0]));
        el.textContent = (s < 3 ? "" : `About ${s < 55 ? Math.max(5, Math.round(s / 5) * 5) + " seconds" : s < 90 ? "a minute" : Math.round(s / 60) + " minutes"} for this part. `) + "Everything else can be changed in the preview.";
      };
      const swapPeople = (a, b, f, end, v) => {
        for (let g = f; g < end; g++) for (const q of ["f", "root", "hands"]) if (tracks[a][q] && tracks[b][q]) [tracks[a][q][g], tracks[b][q][g]] = [tracks[b][q][g], tracks[a][q][g]];
        for (const t of tracks) { t.seen = t.f.filter(Boolean).length / Math.max(1, t.f.length); t.clear = clearly(t); }
        looked = new Map(); raws = new Map(); takes();
        box.querySelectorAll("[data-mv-seen]").forEach(el => { el.textContent = thereWords(tracks[+el.dataset.mvSeen]); });
        dots(v);
      };
      // (0.28, 0.58) the closer look at each chosen person, kept: frames that can't be right looked at again on a copy of
      // their track, which way they face, then their hands and face, with its progress shown. true once it's all there
      const lookAt = async () => {
        const v = pic(), job = MV.job = {off: false};
        let bad = "", part = "";
        const t0 = performance.now(), guessed = isPhoto ? 0 : takesFor(picks.map(x => x[0]));
        busyWith(true); v.pause?.();
        if (!isPhoto) v.controls = false;   // (it moves the video itself: held still, without its controls, so the frames it crops are its own)
        try {
          for (const [k] of picks) {
            let L = looked.get(tracks[k]);
            if (!L) {
              L = {track: {...tracks[k], f: tracks[k].f.slice()}, hands: null, face: null};
              if (!isPhoto && !tracks[k].helper) try {
                L.track.second = !CAPTURE.second ? null : await secondLook(v, L.track, from, step, job, (q, all) => { wait(`Looking again at moments that can't be right: ${Math.round(100 * q / all)}%`); });
                if (CAPTURE.facing) { wait("Checking which way they face…"); L.track.facing = await facingCheck(v, L.track, from, step, job); }
              } catch (e) { console.warn("second look:", e); }   // (it only improves what's there: without it, the movement is made as before)
              if (job.off || !mine()) return false;
              if (!isPhoto && !L.track.f.some(Boolean)) { bad = `${tracks.length > 1 ? `Person ${k + 1}` : "The dancer"} can't be made out well enough to copy. Try a part where a whole person shows clearly.`; return false; }   // (902)
              looked.set(tracks[k], L);
            }
            const h = C.hands && !L.hands, f = C.face && !L.face;
            if (!h && !f) continue;
            part = h && f ? "hands and face" : h ? "hands" : "face";
            job.tick = (q, all) => { wait(`Looking closely at their ${part}: ${Math.round(100 * q / all)}%`); };
            const d = await detailPass(v, L.track, from, step, {hands: h, face: f}, job);
            if (!d || job.off || !mine()) return false;
            if (h) L.hands = d;
            if (f) L.face = d;
          }
          if (guessed >= 3 && !job.off) store.set("scMvPace", Math.max(0.7, Math.min(4, (paceBy() + (performance.now() - t0) / 1000 / (guessed / paceBy())) / 2)));   // (814: the next guess goes by how long this one took)
          return !job.off && mine();
        } catch (e) {
          console.warn("closer look:", e);
          bad = `Couldn't look closely at their ${part}: ${lc(e.message || "the model didn't start").replace(/\.$/, "")}. Try again, or leave it out.`;
          return false;
        } finally {
          if (mine() && !job.off) { busyWith(false); said(bad); if (!isPhoto) v.controls = at !== 3; }
          if (MV.job === job) MV.job = null;
        }
      };
      const chosen = () => {
        const p = pickedNow();
        if (!p.length) return toast("Choose which Sim copies each person.", true), null;
        if (new Set(p.map(x => x[1])).size !== p.length) return toast("Each Sim can copy one person.", true), null;
        return p;
      };
      // each chosen person's movement with these choices, as it comes from the video: kept, so switching back and forth is quick
      // (28 Dec) a person's track and hands as they go on to the Sim: turned round, all through or for a part, where the player says so
      const asTold = (k, d = null) => {
        const L = looked.get(tracks[k]), r = round.get(tracks[k]);
        return r ? turnRound(L.track, d, ...(r.all ? [] : [Math.round(r.from * MOTION_FPS), Math.round(r.to * MOTION_FPS)])) : {track: L.track, detail: d};
      };
      const rawOf = async feet => {
        const key = [feet, C.hands, C.face, C.game, picks.join(";"), picks.map(([k]) => sits.get(tracks[k]) || ""), JSON.stringify(picks.map(([k]) => round.get(tracks[k]) || 0))].join("|");
        if (raws.has(key)) return raws.get(key);
        const game = C.game, into = raws, libs = game && CAPTURE.match ? new Map(await Promise.all(picks.map(async ([, j]) => [j, await danceLib(act(j))]))) : null;   // (0.91: the game's dances, to match the moves to)
        const beat = game && !isPhoto ? await videoBeats(MV.url) : null;   // (1.05: on the beat, as music videos are)
        if (!mine()) return null;
        const beatFrames = n => beat?.beats ? beat.beats.filter(b => b >= from && b <= from + (n - 1) * step).map(b => Math.round((b - from) / step)) : null;
        // (1.00: copied together, so two people dancing as a couple can share one of the game's partner dances)
        const got = await copyTogether(picks.map(([k, j]) => {
          const L = looked.get(tracks[k]), {track, detail: d} = asTold(k, detailWith(C.hands ? L.hands : null, C.face ? L.face : null)), pts = cleanTrack(track);
          if (libs?.get(j)) pts.lib = libs.get(j);
          pts.sits = sits.get(tracks[k]) || "";
          if (beatFrames(pts.length)?.length) pts.beats = beatFrames(pts.length);
          return {pts, track, make: p2 => motionFrom(act(j), p2, feet, false, false, d, null, game ? "game" : "")};
        }));
        if (!mine()) return null;
        if (into.size > 7) into.delete(into.keys().next().value);
        into.set(key, got);
        return got;
      };
      // ---- step 3: the preview, with every choice at hand
      const make = async () => {
        const p = chosen();
        if (!p || busy()) return;
        picks = p;   // (811: the choices are kept once the movement is added, or the box is closed with ×; not after Discard)
        if (await lookAt()) preview();
      };
      // where the people stand, across the picture and away from the camera, round the middle of them (m): [[x, y], ...],
      // or null without a path to go by
      const standing = () => {
        const at0 = picks.map(([k]) => cleanTrack(looked.get(tracks[k])?.track || tracks[k]).root?.[0]);
        if (at0.some(r => !r)) return null;
        const mean = c => at0.reduce((t, r) => t + r[c], 0) / at0.length, mL = mean(0), mD = mean(1);
        return at0.map(r => [r[0] - mL, r[1] - mD]);
      };
      // (pose to pose is meant to stop and start, so Move like a Sims 2 animation isn't smoothed unless it's asked for)
      const gameSmooth = () => {
        if (C.game && smoothWas === null) { smoothWas = fixAll.smooth; fixAll = {...fixAll, smooth: ""}; }
        else if (!C.game && smoothWas !== null) { if (!fixAll.smooth) fixAll = {...fixAll, smooth: smoothWas}; smoothWas = null; }
      };
      const preview = () => {
        go(3); gameSmooth();
        const v = vid(), several = picks.length > 1, at0 = several ? standing() : null, helper = !!tracks[0].helper, n = tracks[0].f.length;
        const how = (k, t, tip = "") => `<label class="sc-check"${tip ? ` title="${tip}"` : ""}><input type="checkbox" data-how="${k}"${C[k] ? " checked" : ""}> ${t}</label>`;
        $b("#scMvChoose").innerHTML = `<h4>Smooth and fix</h4>`
          + (several ? `<div class="sc-seg" role="group" aria-label="Whose movement to fix"><button type="button" class="chip-btn on" data-fix-who="" aria-pressed="true">Everyone</button>${picks.map(([, j]) => `<button type="button" class="chip-btn" data-fix-who="${j}" aria-pressed="false">${esc(nameOf(j))}</button>`).join("")}</div>` : "")
          + `<div id="scMvFix">${fixFields(fixAll, true)}</div>`
          + `<h4>How it's copied</h4>` + how("hands", "Their hands") + how("face", "Their face") + how("game", "Move like a Sims 2 animation", "Pose to pose, as the game's own animations move")
          // (28 Dec) told by the player, person by person: a held squat and someone on a high stool look alike in a video
          + (isPhoto ? "" : picks.map(([k, j]) => field(several ? `${esc(nameOf(j))} sits or stands` : "They sit or stand", `<select data-sits="${k}">${[["", "Work it out"], ["sit", "Sitting all through"], ["stand", "Standing all through"]].map(([v2, t]) => `<option value="${v2}"${(sits.get(tracks[k]) || "") === v2 ? " selected" : ""}>${t}</option>`).join("")}</select>`)).join(""))
          // (1812) turned round by the player: a back read as a front, or the other way about, can't be told from the points themselves
          + picks.map(([k, j]) => { const r = round.get(tracks[k]), len = ((n - 1) / MOTION_FPS).toFixed(1); return `<div title="For someone facing the wrong way, or whose knees bend backwards">` + field(several ? `Turn ${esc(nameOf(j))} round` : "Turn them round", `<select data-round="${k}">${[["", "No"], ["all", "All the way through"], ["part", "For part of it"]].map(([v2, t]) => `<option value="${v2}"${(r ? (r.all ? "all" : "part") : "") === v2 ? " selected" : ""}>${t}</option>`).join("")}</select>`)
            + `</div><div class="sc-two" data-round-part="${k}"${r && !r.all ? "" : " hidden"}>` + [["from", "From (seconds)", r?.from ?? 0], ["to", "To (seconds)", r?.to ?? len]].map(([e, t, v2]) => field(t, `<input type="number" data-round-${e} min="0" max="${len}" step="0.1" value="${(+v2).toFixed(1)}">`)).join("") + `</div>`; }).join("")
          + field("When they turn", `<select id="scMvOrbit"><option value="">They turn</option><option value="1"${C.orbit ? " selected" : ""}>The camera goes round them</option></select>`)
          + (C.orbitGuess ? `<p class="hint">The background slides as they turn, so the camera probably went round them.</p>` : "")
          + `<h4>In the scene</h4>` + (helper ? `<p class="hint">The capture helper can't copy the camera's moves. For those, go back and choose In this window.</p>` : how("cam", "Copy the camera's moves", "Its zoom and framing"))
          + (frames?.light?.some(Boolean) ? how("light", "Copy the lighting") : "")
          + (picks.some(([, j]) => simRec(j)?.motion) ? field("With movement they already have", `<select id="scMvAfter"><option value="1">Put this after it, joined smoothly</option><option value="">Replace it</option></select>`) : "")
          + field("Starts at (seconds on the timeline)", `<input type="number" id="scMvStartAt" min="0" max="59" step="0.1" value="${(Math.round(S.time * 10) / 10).toFixed(1)}">`);
        const sim = $b("#scMvSimBox");
        sim.innerHTML = `<b class="sc-cp-tag">${esc(andList(names()))}</b>`; sim.hidden = $b("#scMvTag").hidden = false;
        cropTo(v);
        $b("#scMvPlayer").innerHTML = playerHtml(several ? "them" : nameOf(picks[0][1]));
        // (seen from the front: across the picture is across the floor; side by side when there's no telling where they stand)
        player = copyPlayer({simBox: sim, bar: $b("#scMvPlayer"), vid: v, from, speed: step * MOTION_FPS, onShow: () => dots(v), onSize: () => cropTo(v),
          sims: picks.map(([, j], q) => ({a: act(j), x: at0 ? -at0[q][0] : -(q - (picks.length - 1) / 2) * 0.9, y: at0 ? -at0[q][1] : 0}))});
        const fixEl = $b("#scMvFix");
        let whose = "", timer = 0;
        const again = () => { clearTimeout(timer); finals = null; $b("#scMvUse").disabled = true; player?.see("now"); timer = setTimeout(() => { if (at === 3) work(n); }, 30); };
        fixEl.onchange = () => { const o = fixRead(fixEl); if (whose === "") { fixAll = o; fixOf.clear(); } else fixOf.set(+whose, o); again(); };
        box.querySelectorAll("[data-fix-who]").forEach(b => { b.onclick = () => {
          whose = b.dataset.fixWho;
          box.querySelectorAll("[data-fix-who]").forEach(x => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); });
          fixEl.innerHTML = fixFields(whose === "" ? fixAll : fixFor(+whose), true);
        }; });
        box.querySelectorAll("[data-how]").forEach(c => { c.onchange = async () => {
          const k = c.dataset.how; C[k] = c.checked;
          if (k === "cam" || k === "light") return;
          if (k === "game") { gameSmooth(); if (whose === "") fixEl.innerHTML = fixFields(fixAll, true); }
          if (C[k] && (k === "hands" || k === "face") && picks.some(([q]) => !looked.get(tracks[q])[k])) {   // (not read yet: the video is looked at again)
            player.play(false);
            const got = await lookAt();
            if (at !== 3 || !player || !mine()) return;
            player.seek(player.t);
            if (!got) { C[k] = c.checked = false; return; }
          }
          again();
        }; });
        const after = $b("#scMvAfter"), startsAt = () => { $b("#scMvStartAt").closest("label").hidden = !!after?.value; };   // (after what they have, it starts where that ends)
        if (after) after.onchange = startsAt;
        startsAt();
        box.querySelectorAll("[data-sits]").forEach(s2 => { s2.onchange = () => { sits.set(tracks[+s2.dataset.sits], s2.value); keepChoices(); again(); }; });
        box.querySelectorAll("[data-round]").forEach(s2 => {
          const k = +s2.dataset.round, part = box.querySelector(`[data-round-part="${k}"]`), [a, b] = ["from", "to"].map(e => part.querySelector(`[data-round-${e}]`)), len = (n - 1) / MOTION_FPS;
          let typed = round.get(tracks[k])?.from !== undefined;   // (2134: times put in are kept while the list goes past the other choices)
          const put = e => {
            typed ||= e.target !== s2;
            if (!typed && s2.value === "part") a.value = Math.min(player?.t || 0, Math.max(0, len - 1)).toFixed(1);   // (from where the preview is)
            part.hidden = s2.value !== "part";
            if (part.hidden) { if (s2.value) round.set(tracks[k], {all: true}); else round.delete(tracks[k]); }
            else {   // (a second at least: a turn there and back in less is taken for a misread, and undone, by Smooth and fix)
              const x = Math.max(0, Math.min(+a.value || 0, len - 1)), y = Math.min(len, Math.max(b.value === "" ? len : +b.value || 0, x + 1.1));
              a.value = x.toFixed(1); b.value = y.toFixed(1); round.set(tracks[k], {from: x, to: y});
            }
            keepChoices(); again();
          };
          s2.onchange = a.onchange = b.onchange = put;
        });
        $b("#scMvOrbit").onchange = e => { C.orbit = !!e.target.value; again(); };
        work(n).then(ok => { if (ok && at === 3 && !stillMotion()) player?.play(true); });
      };
      // (whose movement each Sim has, named over them where several people were found)
      let crop = null;
      const tags = (v, g) => {
        if (!crop || !tracks || tracks.length < 2) return;
        const f = Math.max(0, Math.round((v.currentTime - from) / step));
        g.font = "600 12px system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
        for (const [k, j] of picks) {
          const p = tracks[k].f[f];
          if (!p?.img?.length) continue;
          const b = boxOf(p.img), x = ((b[0] + b[2]) / 2 * v.videoWidth - crop.x) * crop.k, y = Math.max(40, (b[1] * v.videoHeight - crop.y) * crop.k - 16), w = g.measureText(nameOf(j)).width + 14;
          g.fillStyle = "rgb(0 0 0 / .62)"; g.beginPath(); g.roundRect(x - w / 2, y - 10, w, 20, 4); g.fill();
          g.fillStyle = PERSON_COLOURS[k % PERSON_COLOURS.length]; g.fillText(nameOf(j), x, y + 1);
        }
      };
      // the video's half of the preview, closed in on the people copied
      const cropTo = v => {
        const pane = $b("#scMvPane"), pw = pane.clientWidth, ph = pane.clientHeight, W = v.videoWidth, H = v.videoHeight, bs = picks.flatMap(([k]) => tracks[k].f.filter(p => p?.img?.length).map(p => boxOf(p.img)));
        if (!bs.length || !W || !pw || !ph) return;
        const end = (c, q) => { const s = bs.map(b => b[c]).sort((x, y) => x - y); return s[Math.max(0, Math.min(s.length - 1, Math.round(q * (s.length - 1))))]; };
        let x0 = end(0, 0.02) * W, y0 = end(1, 0.02) * H, x1 = end(2, 0.98) * W, y1 = end(3, 0.98) * H;
        const pad = 0.1 * (y1 - y0), A = pw / ph;
        x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(W, x1 + pad); y1 = Math.min(H, y1 + pad);
        const h = Math.max(y1 - y0, (x1 - x0) / A, H * 0.35), sc = ph / h;
        // (centred on them, moved in so no edge of the picture shows, unless the picture is the smaller)
        const start = (lo, hi, size, all) => size >= all ? (all - size) / 2 : Math.max(0, Math.min(all - size, (lo + hi) / 2 - size / 2));
        const px = start(x0, x1, h * A, W), py = start(y0, y1, h, H);
        crop = {x: px, y: py, k: sc};
        v.style.cssText = `position:absolute;max-width:none;max-height:none;object-fit:fill;width:${W * sc}px;height:${H * sc}px;left:${-px * sc}px;top:${-py * sc}px`;
      };
      const clampT = t => Math.max(-63000, Math.min(63000, Math.round(t)));
      // the movements as they'd go into the scene (finals), given to the preview, with what the fixes did in words
      const work = async n => {
        const me = ++workN;
        finals = null; $b("#scMvUse").disabled = true;
        const slow = setTimeout(() => { if (me === workN && mine()) wait("Making the movement…"); }, 400);
        let bad = "";
        try {
          const wantFeet = q => fixFor(picks[q][1]).carry, some = picks.some((_, q) => wantFeet(q));
          const plain = await rawOf(false), feet = plain && some ? await rawOf(true) : plain;
          if (me !== workN || !mine() || !plain || !feet) return false;
          // (0.20) when the camera went round them, the turning of the one this was opened for (else the first) is the
          // camera's, and the others turn by what's left of theirs; travel is left out, as it was added up in the turned frame
          const leadQ = Math.max(0, picks.findIndex(([, j]) => j === i)), bare = m => { const {report, ...rest} = m; return {...rest, at: 0}; };
          const turned = list => list.map(m => { if (!C.orbit) return bare(m); const base = list[leadQ].turn, {x, y, ...rest} = bare(m); return {...rest, turn: rest.turn.map((t, f) => clampT(t - (base[f] || 0)))}; });
          const A = turned(plain), F = turned(feet), now = picks.map(([, j], q) => fixed(act(j), wantFeet(q) ? F[q] : A[q], fixFor(j))), reports = picks.map((_, q) => (wantFeet(q) ? feet : plain)[q].report);
          finals = {now, lead: bare((wantFeet(leadQ) ? feet : plain)[leadQ]), leadQ, reports};
          player?.set({was: A.map(m => [m]), now: now.map(m => [m]), dur: (n - 1) / MOTION_FPS});
          $b("#scMvUse").disabled = false;
          const b = picks.map(([, j], q) => fixMetrics(act(j), A[q])), x = picks.map(([, j], q) => fixMetrics(act(j), now[q])), seen = Math.min(...picks.map(([k]) => tracks[k].seen)), many = picks.length > 1;
          const followed = `The dancer${many ? "s were" : " was"} followed ${seen >= 0.97 ? "all the way through" : seen >= 0.85 ? "nearly all the way through" : `for ${Math.round(seen * 100)}% of it, and the rest is filled in`}.`;
          const dim = !isPhoto && picks.some(([k]) => { const f = looked.get(tracks[k]).track.f; return hardToSee({...tracks[k], seen: f.filter(Boolean).length / f.length, clear: clearly({f})}); });   // (902)
          $b("#scCpSay").innerHTML = hintMore(esc([followed, ...(dim ? [`${many ? "Someone" : "The dancer"} was hard to make out most of the time, so this copy may be wrong.`] : []),
            ...(isPhoto ? [] : reports.map((r, q) => { const s = sitWords(r); return s && many ? `${names()[q]}: ${s}` : s; }).filter(Boolean)),
            ...(!isPhoto && !dim && seen < 0.7 ? ["Where someone is half hidden, how they lean is a guess."] : []), ...fixWords(names(), b, x, picks.every(([, j]) => fixFor(j).smooth === "strong"), picks.map(([, j]) => fixFor(j)))].join(" ")),
            picks.map((_, q) => (many ? `<b>${esc(names()[q])}:</b> ` : "") + esc(`${reports[q] ? `${reportHead(reports[q])} ${reportLine(reports[q], S.scene.free, false)} ` : ""}${fixFigures(b[q], x[q])}`)).join("</p><p>"));
          return true;
        } catch (e) {
          console.warn("copy box:", e);
          bad = `Couldn't make the movement: ${lc(e.message || "a step went wrong").replace(/\.$/, "")}. Try other choices.`;
          return false;
        } finally { clearTimeout(slow); if (me === workN && mine()) said(bad); }
      };
      // (0.31) several people copied together: each Sim placed as their person stands, across the picture and how far
      // from the camera (the path from the picture, cleanTrack's root, at the start), round where the Sims are now,
      // seen from where the scene's camera looks (0.55: with a camera that moved too, as they stand in its first frame). [[j, {x, y}], ...]
      const layoutFrom = picks => {
        if (picks.length < 2) return [];
        picks = picks.filter(([, j]) => !simRec(j)?.locked && !simRec(j)?.seat);   // (locked or seated Sims stay where they are)
        if (picks.length < 2) return [];
        const at0 = picks.map(([k, j]) => [j, cleanTrack(tracks[k]).root?.[0]]);
        if (at0.some(([, r]) => !r)) return [];
        const yaw = cam().yaw || 0, right = [-Math.cos(yaw), Math.sin(yaw)], away = [-Math.sin(yaw), -Math.cos(yaw)];
        const mean = c => at0.reduce((t, [, r]) => t + r[c], 0) / at0.length, mL = mean(0), mD = mean(1);
        const places = at0.map(([j]) => simRec(j).place), cx = places.reduce((t, pl) => t + (pl.x || 0), 0) / places.length, cy = places.reduce((t, pl) => t + (pl.y || 0), 0) / places.length;
        return at0.map(([j, r]) => { const l = r[0] - mL, d = r[1] - mD; return [j, {x: Math.round((cx + l * right[0] + d * away[0]) * 1000) / 1000, y: Math.round((cy + l * right[1] + d * away[1]) * 1000) / 1000}]; });
      };
      // (0.30) a photo's people as poses: each chosen Sim takes the pose of the first frame (and the face, as its
      // sliders, if that was ticked), in one step of Undo
      const usePose = async (made, picks, lightT = null) => {
        if (S.playing) return toast("Stop the timeline first, then use the pose.", true);
        made = made.filter(([j]) => { const a = act(j); return a?.sk && !a.rec.locked && !a.busy; });
        if (!made.length) return toast("Couldn't use the pose: those Sims are locked or still loading. Unlock them under In the scene, or wait a moment.", true);
        const keys = made.map(([j]) => "s" + j), where = layoutFrom(picks.filter(([, j]) => made.some(([m]) => m === j)));
        for (const [j] of made) { const a = act(j); if (a) a.pins = null; }
        const up = made.filter(([j, mo]) => simRec(j).seat && standsIn(act(j), mo)).map(([j]) => j);   // (1402)
        await change(lightT ? [...keys, "bg"] : keys, async () => {
          if (up.length) { up.forEach(offSeat); await refresh(); }
          for (const [j, pl] of where) Object.assign(simRec(j).place, pl);   // (0.31: placed as they stand in the photo)
          if (lightT) { S.scene.lighttrack = {at: 0, fps: MOTION_FPS, v: lightT[0]}; S.scene.light = "copied"; }   // (0.32: lit as the photo is)
          for (const [j, mo] of made) {
            const a = act(j);
            if (!a?.sk) continue;
            const sk2 = moved({rec: {motion: {...mo, at: 0}}}, M.copySk(a.start0 || a.sk), 0);
            a.sk.q = sk2.q.map(q => q.slice()); a.sk.t = sk2.t.map(t => t.slice());
            const fw = movedFace({rec: {motion: {...mo, at: 0}}}, 0);
            if (fw) { delete fw.look_x; delete fw.look_y; a.rec.face = {...(a.rec.face || {}), ...Object.fromEntries(Object.entries(fw).filter(([, v]) => Math.abs(v) > 0.02).map(([k, v]) => [k, Math.round(v * 100) / 100]))}; }
            a.rec.look = "";
            limit(a);
          }
        });
        closeDialog();
        for (const [j] of made) { const a = act(j); if (a) { posed(a); express(a); } }
        draw(); sideAndTop();
        toast(made.length > 1 ? "Poses copied from the photo." : "Pose copied from the photo.");
      };
      // (0.52) picking who to follow: the part's shots one by one (or the moments it wasn't sure of), the video
      // stopped at each; a click on a person pins them as the person number chosen, from that moment
      const shotStops = () => {
        const a = trim?.from ?? 0, b = trim?.to ?? 0, starts = [a, ...cuts.filter(c => c > a + 0.05 && c < b - 0.1)];
        return starts.map((s, j) => Math.min(s + 0.12, (starts[j + 1] ?? b) - 0.02));
      };
      // the stops while picking, as the part and its cuts are now (2311: moments outside a part made shorter were still asked for)
      const stopsNow = () => {
        const v = vid(), P = pickMode;
        if (!P || !v) return;
        if (P.kind === "shots") P.stops = shotStops();
        else {
          const now = P.own[P.at];
          P.own = P.all.filter(m => m.t >= trim.from - 0.01 && m.t <= trim.to + 0.01);
          if (!P.own.length) { endPick(v); return void toast("None of the moments to check are in this part. Press Find the people again."); }
          P.stops = P.own.map(m => m.t);
          P.at = P.own.includes(now) ? P.own.indexOf(now) : Math.min(P.at, P.own.length - 1);
          if (P.own[P.at] !== now) P.who = P.own[P.at].who;
        }
        P.at = Math.max(0, Math.min(P.at, P.stops.length - 1));
        pickBar(v);
      };
      const pickBar = v => {
        const bar = body.querySelector("#scMvPickBar");
        if (!bar) return;
        bar.hidden = !pickMode;
        if (!pickMode) return;
        const P = pickMode, here = pins.filter(p => Math.abs(p.t - v.currentTime) < 0.15).map(p => p.who);
        const key = [P.kind, P.at, P.stops.length, P.who, pins.length, here.join()].join("|");
        if (bar.dataset.key === key) return;   // (only when something changed: a button keeps its focus while the video plays)
        bar.dataset.key = key;
        bar.innerHTML = `<p class="hint">${P.kind === "shots" ? `Shot ${P.at + 1} of ${P.stops.length}` : `Moment ${P.at + 1} of ${P.stops.length} it wasn't sure of Person ${P.who + 1}`}: click Person ${P.who + 1} on the video${here.includes(P.who) ? " (picked here)" : ""}. You can also stop the video anywhere and click.</p>`
          + `<div class="sc-seg" role="group" aria-label="Which person">${PERSON_COLOURS.map((c, k) => `<button type="button" class="chip-btn${k === P.who ? " on" : ""}" data-pick-who="${k}" aria-pressed="${k === P.who}" style="border-color:${c}">Person ${k + 1}</button>`).join("")}</div>`
          + `<div class="sc-tools"><button type="button" class="btn small" data-pick-go="-1"${P.at ? "" : " disabled"}>Previous</button><button type="button" class="btn small" data-pick-go="1"${P.at < P.stops.length - 1 ? "" : " disabled"}>Next</button>`
          + `<button type="button" class="btn small" id="scPickClear"${here.length ? "" : " disabled"}>Clear here</button><button type="button" class="btn small primary" id="scPickDone">Done (${pins.length} picked)</button></div>`;
      };
      const goStop = (v, j) => {
        if (!pickMode) return;
        pickMode.at = Math.max(0, Math.min(pickMode.stops.length - 1, j));
        if (pickMode.own) { pickMode.shown = pickMode.own[pickMode.at]; pickMode.who = pickMode.shown.who; }   // (a moment it wasn't sure of: who it's about)
        v.pause(); v.currentTime = pickMode.stops[pickMode.at]; pickBar(v);
      };
      // (2321) Next or Done at a click that found no one, not clicked again: they aren't there, so the click goes, or it was asked about after every search
      const notThere = () => { const m = pickMode.own?.[pickMode.at]; if (m?.missed && m === pickMode.shown) pins = pins.filter(p => p !== m.missed); };   // (only a moment they were taken to)
      const startPick = (v, kind, stops = null, whos = null, missed = null) => {
        if (isPhoto || !v.duration) return;
        if (busy()) return toast("Wait for Find the people to finish, then pick.", true);   // (the search moves the same video)
        stops = stops || shotStops();
        if (!stops.length) return;
        const all = whos && stops.map((t, j) => ({t, who: whos[j], missed: missed?.[j]}));   // (the moments it wasn't sure of; own: those in the part)
        pickMode = {kind, stops, all, own: all, at: 0, who: pickMode?.who ?? 0};
        stopsNow();
        if (!pickMode) return;
        goStop(v, 0); dots(v);
      };
      const endPick = v => { if (!pickMode) return; pickMode = null; pickBar(v); dots(v); how(); };
      body.addEventListener("click", e => {
        const v = body.querySelector("#scMvVid");
        if (!pickMode || !v) return;
        const w = e.target.closest("[data-pick-who]"), go = e.target.closest("[data-pick-go]");
        if (w) { pickMode.who = +w.dataset.pickWho; pickBar(v); return; }
        if (go) { if (+go.dataset.pickGo > 0) notThere(); goStop(v, pickMode.at + +go.dataset.pickGo); dots(v); return; }
        if (e.target.closest("#scPickClear")) { pins = pins.filter(p => Math.abs(p.t - v.currentTime) >= 0.15); pickBar(v); dots(v); return; }
        if (e.target.closest("#scPickDone")) { notThere(); endPick(v); return; }
        if (e.target !== v || !v.videoWidth) return;
        const r = v.getBoundingClientRect(), sc = Math.min(r.width / v.videoWidth, r.height / v.videoHeight);
        const x = (e.clientX - r.left - (r.width - v.videoWidth * sc) / 2) / (v.videoWidth * sc), y = (e.clientY - r.top - (r.height - v.videoHeight * sc) / 2) / (v.videoHeight * sc);
        if (x < 0 || x > 1 || y < 0 || y > 0.88) return;   // (the video's own controls)
        e.preventDefault(); e.stopImmediatePropagation(); v.pause();
        const t = Math.round(v.currentTime * 1000) / 1000;
        pins = pins.filter(p => !(p.who === pickMode.who && Math.abs(p.t - t) < 0.15));
        pins.push({who: pickMode.who, t, x: Math.round(x * 1000) / 1000, y: Math.round(y * 1000) / 1000});
        pins.sort((a, b) => a.t - b.t);
        pickBar(v); dots(v);
        if (pickMode.kind === "shots" && pickMode.at < pickMode.stops.length - 1) setTimeout(() => goStop(v, pickMode ? pickMode.at + 1 : 0), 250);   // (on to the next shot)
      }, true);
      const dots = v => {   // (who is who: each person's lines and number on the video)
        const cv = body.querySelector("#scMvDots");
        if (!cv || !v.videoWidth) return;
        cv.width = at === 3 ? cv.clientWidth : v.clientWidth; cv.height = at === 3 ? cv.clientHeight : v.clientHeight;
        const g = cv.getContext("2d"); g.clearRect(0, 0, cv.width, cv.height);
        if (at === 3) return tags(v, g);
        const sc = Math.min(cv.width / v.videoWidth, cv.height / v.videoHeight), ox = (cv.width - v.videoWidth * sc) / 2, oy = (cv.height - v.videoHeight * sc) / 2;
        for (const p of isPhoto ? [] : pins) {   // (0.52: the clicks near this moment: a ring and the number)
          if (Math.abs(p.t - v.currentTime) > 0.15) continue;
          const px = ox + p.x * v.videoWidth * sc, py = oy + p.y * v.videoHeight * sc;
          g.strokeStyle = PERSON_COLOURS[p.who % PERSON_COLOURS.length]; g.lineWidth = 3;
          g.beginPath(); g.arc(px, py, 14, 0, 2 * Math.PI); g.stroke();
          g.font = "bold 14px system-ui, sans-serif"; g.fillStyle = g.strokeStyle; g.fillText(String(p.who + 1), px - 4, py + 5);
        }
        if (pickMode) pickBar(v);
        if (!tracks || pickMode) return;
        const f = isPhoto ? 0 : Math.round((v.currentTime - from) / step), xy = p => [ox + p[0] * v.videoWidth * sc, oy + p[1] * v.videoHeight * sc];
        const LINES = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28]];
        tracks.forEach((tr, k) => {
          const p = tr.f[f];
          if (!p) return;
          g.strokeStyle = PERSON_COLOURS[k % PERSON_COLOURS.length]; g.lineWidth = 3;
          for (const [x, y] of LINES) { const [ax, ay] = xy(p.img[x]), [bx, by] = xy(p.img[y]); g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke(); }
          const [nx, ny] = xy(p.img[0]);
          g.font = "bold 16px system-ui, sans-serif"; g.fillStyle = "#000"; g.fillRect(nx - 10, ny - 34, 20, 22); g.fillStyle = g.strokeStyle; g.fillText(String(k + 1), nx - 5, ny - 17);
        });
      };
      // (click a person on the video: they're given to the Sim this was opened for; whoever had that Sim gives it up)
      body.addEventListener("click", e => {
        const cv = body.querySelector("#scMvDots"), v = body.querySelector("#scMvVid, #scMvImg");
        if (at !== 2 || busy() || !tracks || !cv || !v || e.target !== v || !v.videoWidth) return;
        const r = v.getBoundingClientRect(), sc = Math.min(r.width / v.videoWidth, r.height / v.videoHeight);
        const x = (e.clientX - r.left - (r.width - v.videoWidth * sc) / 2) / (v.videoWidth * sc), y = (e.clientY - r.top - (r.height - v.videoHeight * sc) / 2) / (v.videoHeight * sc);
        if (y > 0.88 && !isPhoto) return;   // (the video's own controls)
        const f = isPhoto ? 0 : Math.round((v.currentTime - from) / step);
        let best = -1, bd = 0.25;
        tracks.forEach((tr, k) => {
          const p = tr.f[f];
          if (!p) return;
          const b = boxOf(p.img), inside = x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3], d = inside ? 0 : Math.hypot(x - (b[0] + b[2]) / 2, y - (b[1] + b[3]) / 2);
          if (d < bd) { bd = d; best = k; }
        });
        if (best < 0) return;
        e.preventDefault();
        body.querySelectorAll("[data-mv-who]").forEach(sel => { if (+sel.dataset.mvWho === best) sel.value = String(i); else if (sel.value === String(i)) sel.value = ""; });
        takes(); keepChoices();
        toast(`Person ${best + 1} chosen for ${act(i)?.sim?.first || "this Sim"}.`);
      });
      // a photo's poses: each chosen Sim takes the pose of the person given to them
      const useThePose = async () => {
        const p = chosen();
        if (!p || busy()) return;
        picks = p; C.game = false; store.set("scMvHands", C.hands); store.set("scCopyFace", C.face); store.set("scMvFeet", fixAll.carry);   // (one pose has nothing to ease between)
        if ($b("#scMvLight")) store.set("scMvLight", C.light);
        if (!await lookAt()) return;
        const got = await rawOf(!!fixAll.carry);
        if (got) usePose(picks.map(([, j], q) => { const {report, ...mo} = got[q]; return [j, {...mo, at: 0}]; }), picks, C.light && frames?.light?.some(Boolean) ? lightTrack(frames.light, 2, frames.cuts) : null);
      };
      // ---- into the scene, in one step of Undo
      const add = async () => {
        if (busy()) return toast("Wait until the video has been looked at, then try again.", true);   // (0.74: they read the same video)
        if (!finals) return;
        const {now, leadQ, reports} = finals, n = now[0].lift.length, dur = (n - 1) / MOTION_FPS, leadJ = picks[leadQ][1];
        const at0 = Math.max(0, Math.min(60 - dur, Math.round((+$b("#scMvStartAt")?.value || 0) * 10) / 10));
        const lightT = C.light && frames?.light?.some(Boolean) ? lightTrack(frames.light, n, frames.cuts) : null;   // (0.32)
        const made = picks.map(([k, j], q) => [j, {...now[q], at: at0, name: `${name}, person ${k + 1}`.slice(0, 120), src: tracks[k].helper ? "helper" : "window"}]);   // (the report stays in the page, not in the scene; src: how it was made, a field scenes have always had, so an older tracker still opens them)
        // (0.28) the scene's limit on copied movement (as the tracker checks it when saving: MAX_SCENE_MOTION), checked
        // now rather than when the scene saves; fingers and the face make each copy bigger
        const size = mo => mo ? mo.q.length + (mo.face ? mo.face.v.length : 0) : 0, mine2 = new Set(made.map(([j]) => j));
        const keepOld = !!$b("#scMvAfter")?.value;   // (0.34: after their movement, it's kept too)
        if (S.actors.reduce((t, a, j) => t + (mine2.has(j) && !keepOld ? 0 : copiedMoves(a.rec).reduce((u, m) => u + size(m), 0)), 0) + made.reduce((t, [, mo]) => t + size(mo), 0) > MAX_SCENE_MOTION)
          return toast("Couldn't add this movement: the scene would hold too much copied movement. Use a shorter part, fewer people or untick hands and face, then try again.", true);
        // (0.34) after what they have: every pick starts at the same moment (the latest end among them, so people
        // copied together stay in step), each carrying on from where their own last movement left them
        let at1 = at0;
        const lead = {...finals.lead};   // (as copied, for the camera's framing)
        if (keepOld) {
          const chains = made.map(([j]) => copiedMoves(simRec(j)));
          if (chains.some(c => c.length >= 8)) return toast("Couldn't put this after it: a Sim can have up to 8 movements. Try Replace it.", true);
          const start = Math.max(0, ...chains.filter(c => c.length).map(c => moveEnd(c.at(-1))));
          if (start + dur > 60.001) return toast("Couldn't put this after it: it would end after 60 seconds, the timeline's longest. Use a shorter part, or Replace it.", true);
          at1 = Math.round(start * 100) / 100;
          const carryOn = (m, last) => {
            const n2 = last.lift.length, T = last.turn[n2 - 1] / 1000, X = last.x?.[n2 - 1] || 0, Y = last.y?.[n2 - 1] || 0, c = Math.cos(T), s2 = Math.sin(T), t0 = m.turn[0];   // (0.55: the turn starts as the person faces the camera; after a movement it carries on from where that one left them)
            const xs = m.x || m.lift.map(() => 0), ys = m.y || m.lift.map(() => 0), keep = v => Math.max(-100000, Math.min(100000, Math.round(v)));
            m.turn = m.turn.map(v => clampT(v - t0 + T * 1000));
            if (X || Y || m.x) { m.x = xs.map((v, f) => keep(X + c * v - s2 * ys[f])); m.y = xs.map((v, f) => keep(Y + s2 * v + c * ys[f])); }
          };
          made.forEach(([j, m], q) => {
            m.at = at1;
            if (!chains[q].length) return;   // (no movement yet: this is their first, at the shared start)
            carryOn(m, chains[q].at(-1)); m.after = true;
            if (j === leadJ) carryOn(lead, chains[q].at(-1));
          });
        }
        // (0.20) the camera copied from the framing of the person this was opened for (else the first chosen)
        const camtrack = C.cam && !tracks[0].helper ? {...cameraFrom(asTold(picks[leadQ][0]).track.f, MV.frames, lead, C.orbit, at1, act(leadJ)), name: name.slice(0, 120)} : null;
        rememberAll();
        const where = layoutFrom(picks);
        player?.play(false);
        MV.used = true;
        S.refVideo && S.refVideo.url !== MV.url && URL.revokeObjectURL(S.refVideo.url);
        S.refVideo = {url: MV.url, from, at: at1, speed: step * MOTION_FPS, who: made.map(([j]) => S.scene.sims[j].guid)};   // (0.34: at, where this video's movement starts)
        const kept = {id: srcId || "", from: Math.round(from * 1000) / 1000, at: Math.round(at1 * 1000) / 1000, speed: Math.round(step * MOTION_FPS * 1000) / 1000, who: [...S.refVideo.who]};   // (0.47)
        S.refVideo.id = kept.id;
        REF_LOCAL.set(kept, S.refVideo);
        closeDialog();
        const lastEnd = Math.max(at1 + dur, ...made.map(([, m]) => moveEnd(m)));
        const up = made.filter(([j, m]) => simRec(j).seat && act(j)?.sk && standsIn(act(j), m)).map(([j]) => j);   // (1402)
        await change(["bg", ...made.map(([j]) => "s" + j)], async () => {
          up.forEach(offSeat);
          made.forEach(([j, m], q) => {
            const {after: was, ...mm} = m;
            if (FIXED.has(now[q])) FIXED.add(mm);   // (already through Smooth and fix)
            if (was) simRec(j).more = [...(simRec(j).more || []), mm];
            else { simRec(j).motion = mm; delete simRec(j).more; }
          });
          if (tl().len < lastEnd) tl().len = LENGTHS.find(x => x >= lastEnd) || 60;
          for (const [j, pl] of where) Object.assign(simRec(j).place, pl);   // (0.31: placed as they stood)
          if (lightT) { S.scene.lighttrack = {at: at1, fps: MOTION_FPS, v: lightT.flat()}; S.scene.light = "copied"; }   // (0.32: lit as the video is, as it changes)
          if (camtrack) S.scene.camtrack = camtrack;
          S.scene.refvideo = kept;
          if (up.length) await refresh();
        });
        made.forEach(([j], q) => { if (reports[q]) MOTION_REPORTS.set(simRec(j)?.guid || "", reports[q]); });
        if (!kept.id && srcFile && srcFile.size <= REF_KEEP_MAX) {   // (0.47: sent while the player carries on; the scene says which once it's there)
          const ref = S.refVideo;
          sendVideo(srcFile, null, () => !S.open).then(id => {
            if (!id) return;
            kept.id = id; ref.id = id; srcId ||= id;
            if (S.open && S.scene.refvideo === kept) { S.dirty = true; sideAndTop(); }   // (now kept with the scene: Save keeps it)
          }).catch(() => {});
        }
        S.anim = true; S.time = at1; sideAndTop(); render(); scrub(at1);   // (drawn again with the timeline there, then as the movement has them)
        toast(made.length > 1 ? "Their movement is on the timeline. Press Play to watch it." : "The movement is on the timeline. Press Play to watch it.");   // (8.37, item 29)
      };
      $b("#scMvFind").onclick = () => { const v = pic(); if (v && (isPhoto || trim)) (byHelper() ? helperFind : find)(v, isPhoto ? 0.2 : long); };
      $b("#scMvMake").onclick = () => make();
      $b("#scMvUse").onclick = () => isPhoto ? useThePose() : add();
      $b("#scMvBack").onclick = () => go(at - 1);
      $b("#scMvDiscard").onclick = () => {
        letGo = true;
        // (810) the tracker's own copy of the video goes too, unless this scene or a step of Undo has it (the tracker looks in what's saved)
        if (srcId && !JSON.stringify([S.scene, S.done, S.undone]).includes(srcId)) api("/api/studio/video/drop", {id: srcId}).catch(() => {});
        shut();
      };
      $b("#scMvFile").onclick = $b("#scMvOther").onclick = () => fin.click();
      box.addEventListener("dragover", e => { if ([...(e.dataTransfer?.items || [])].some(x => x.kind === "file")) { e.preventDefault(); box.classList.add("sc-drop"); } });
      box.addEventListener("dragleave", e => { if (!box.contains(e.relatedTarget)) box.classList.remove("sc-drop"); });
      const layer = $("#scDialog"), guard = e => { if (!box.isConnected) { layer.removeEventListener("dragover", guard); layer.removeEventListener("drop", guard); return; } if (!box.contains(e.target)) e.preventDefault(); };
      layer.addEventListener("dragover", guard); layer.addEventListener("drop", guard);   // (a drop beside the dialog doesn't open the file in the tab)
      box.addEventListener("drop", e => {
        const f = e.dataTransfer?.files?.[0];
        box.classList.remove("sc-drop");
        if (!f) return;
        e.preventDefault();
        if (!/^video\//.test(f.type) && !/\.(mp4|webm|mov|m4v)$/i.test(f.name) && !isImage(f)) return toast("Couldn't use that file: it isn't a video or a photo. Try an MP4 or a JPEG.", true);
        openFile(f);
      });
      const isImage = f => /^image\//.test(f.type) || /\.(jpe?g|png|webp)$/i.test(f.name);
      const openFile = f => { const nm = f.name.replace(/\.[^.]+$/, "").slice(0, 80); if (isImage(f)) openPhoto(f, nm || "A photo"); else { open(URL.createObjectURL(f), nm || "A video"); srcFile = f; srcId = ""; } };
      fin.onchange = () => { const f = fin.files[0]; fin.value = ""; if (f) openFile(f); };
      box.querySelector("#scMvGet").onclick = async e => {
        const url = box.querySelector("#scMvUrl").value.trim(), b = e.currentTarget;
        if (!url) return box.querySelector("#scMvUrl").focus();
        b.disabled = true; $b("#scMvStartSay").innerHTML = loadingHtml("Getting the video");
        try {
          const got = await api("/api/studio/video/fetch", {url});
          const r = await fetch(`/api/studio/video?id=${got.id}`);
          if (!r.ok) throw new Error("the tracker didn't send it");
          if (mine()) { srcFile = null; srcId = got.id; } if (mine()) open(URL.createObjectURL(await r.blob()), (((n) => { try { return decodeURIComponent(n); } catch { return n; } })(url.split(/[?#]/)[0].split("/").pop() || "") || "A video").replace(/\.[^.]+$/, "").slice(0, 80));
        } catch (err) {
          if (!mine()) return;
          const why = lc(String(err.message || "the tracker didn't answer")).replace(/\.$/, "");
          $b("#scMvStartSay").innerHTML = `<p class="err">Couldn't get that video: ${stopped(esc(why))}${/choose it instead/.test(why) ? "" : " Try again."}</p>`;
        }
        finally { b.disabled = false; }
      };
      if (restore) open(restore.url, restore.name, restore);
    });
  }
