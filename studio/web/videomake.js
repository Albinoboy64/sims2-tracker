/* Sims 2 Tracker Studio: the video editor's drawing (1.07). Two jobs:

   1. Add to my video (from Scene's Save picture or video): the timeline, what's playing, or a still picture, drawn into a clip
      of the player's video. Scene's own code plays it as it always does, but on a clock this file moves on one frame
      at a time (a thirtieth of a second), into a second, full-size view of the scene, so no frame is ever dropped
      however long a frame takes to draw. The clip is written as an MP4 with the timeline's sounds.
   2. Make the video: every frame of the whole video drawn by the editor's own drawAt (what the preview shows), its
      sound mixed in an OfflineAudioContext, and the MP4 written in pieces the tracker appends; a stopped write
      carries on from the last piece it kept, as the music video maker's does.

   The MP4 boxes are mp4write.js's (window.StudioMp4); the editor is videoedit.js (window.StudioVideos). */
(() => {
  "use strict";
  const FPS = 30, KEY_EVERY = 2 * FPS, PIECE = 2_000_000, CLIP_W = 1920, CLIP_H = 1080, MAX_CLIP = 60;
  const SIZES = {"720": [1280, 720], "1080": [1920, 1080]};
  const X = () => window.StudioMp4, K = () => window.StudioScene.kit, V = () => window.StudioVideos;
  const rid = () => [...crypto.getRandomValues(new Uint8Array(4))].map(b => b.toString(16).padStart(2, "0")).join("");
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const errText = e => String(e?.message || e || "something went wrong").replace(/^Couldn't [^:]*: /, "").replace(/\. Try again\.$|\.$/, "");
  const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

  // ---------------------------------------------------------------- the clock Scene plays on while a clip is drawn
  // performance.now and requestAnimationFrame answer this clock's time, and the frame callbacks run only when it's
  // moved on. Requests still out (a game dance's next move) are waited for before each step, so every frame shows
  // what Scene would have shown at that moment.
  function stepClock() {
    const realNow = performance.now, realRaf = window.requestAnimationFrame, realCaf = window.cancelAnimationFrame, realFetch = window.fetch;
    const ownNow = Object.prototype.hasOwnProperty.call(performance, "now");
    let now = realNow.call(performance), n = 0, out = 0, lastOut = 0;
    const queue = new Map();
    performance.now = () => now;
    window.requestAnimationFrame = cb => { const id = 2e9 + ++n; queue.set(id, cb); return id; };
    window.cancelAnimationFrame = id => { if (!queue.delete(id)) realCaf.call(window, id); };
    window.fetch = (...a) => { out++; lastOut = Date.now(); return realFetch.apply(window, a).finally(() => { out--; lastOut = Date.now(); }); };
    return {
      get now() { return now; },
      get queued() { return queue.size; },
      realFrame: () => new Promise(r => realRaf.call(window, () => r())),
      async settle() {   // (no request out, and none for 60 ms: a fetched move has been read and queued)
        const t0 = Date.now();
        while ((out > 0 || Date.now() - lastOut < 60) && Date.now() - t0 < 20000) await wait(out > 0 ? 10 : 20);
      },
      run(ms) {
        now += ms;
        const q = [...queue.values()];
        queue.clear();
        for (const cb of q) { try { cb(now); } catch (e) { console.error(e); } }
      },
      restore() {
        if (ownNow) performance.now = realNow; else delete performance.now;
        window.requestAnimationFrame = realRaf; window.cancelAnimationFrame = realCaf; window.fetch = realFetch;
        for (const cb of queue.values()) realRaf.call(window, cb);   // (what's still playing carries on, on the real clock)
        queue.clear();
      },
    };
  }

  // ---------------------------------------------------------------- writing an MP4 through the tracker
  // send(op, body) posts one piece to the clip's or the video's own route; the file is head, sound, pictures, index
  async function sendBytes(send, data, at, last) {
    for (let p = 0; p < data.length; p += PIECE) {
      const piece = data.subarray(p, p + PIECE), end = p + PIECE >= data.length;
      await send({op: "add", at: at + p, data: X().b64(piece), ...(end && last ? last : {})});
    }
    return at + data.length;
  }
  // an H.264 encoder whose pieces are gathered for flush(); frames must come out in order (the file has no
  // reordering table), as Chromium's encoder gives them
  function encoder(cfg, first = 0) {
    const st = {sizes: [], keys: [], pend: [], pendBytes: 0, avcC: null, err: null, out: first, lastTs: -1};
    const e = new VideoEncoder({
      output: (c, md) => {
        const d = new Uint8Array(c.byteLength); c.copyTo(d);
        if (md?.decoderConfig?.description) { const desc = new Uint8Array(md.decoderConfig.description); if (st.avcC && st.avcC.join() !== desc.join()) st.err = new Error("the picture's settings changed"); st.avcC = desc; }
        if (c.timestamp < st.lastTs) st.err = new Error("the video encoder put frames out of order");
        st.lastTs = c.timestamp;
        if (c.type === "key") st.keys.push(st.out + 1);
        st.sizes.push(d.length); st.pend.push(d); st.pendBytes += d.length; st.out++;
      },
      error: x => { st.err = x; }});
    e.configure(cfg);
    st.enc = e;
    st.add = async (canvas, f) => {
      const vf = new VideoFrame(canvas, {timestamp: Math.round(f * 1e6 / FPS), duration: Math.round(1e6 / FPS)});
      try { e.encode(vf, {keyFrame: f === first || f % KEY_EVERY === 0}); } finally { vf.close(); }
      while (e.encodeQueueSize > 3 && !st.err) await new Promise(r => { e.addEventListener("dequeue", r, {once: true}); setTimeout(r, 100); });
      if (st.err) throw st.err;
    };
    st.take = () => { const data = X().cat(st.pend); st.pend = []; st.pendBytes = 0; return data; };
    return st;
  }

  // ---------------------------------------------------------------- 1. Add to my video
  // what can be added from Scene now: the timeline (when it has anything on it), what's playing, a still picture
  function sceneChoices() {
    const k = K(), S = k.S, T = k.tl();
    const hasTimeline = S.scene.sims.some(r => (r.keys || []).length || r.motion || r.sound) || (S.scene.camkeys || []).length > 1 || !!S.scene.music || !!S.scene.camtrack;
    const playing = S.playing && !S.playing.timeline ? S.playing : null;
    return {timeline: hasTimeline ? Math.min(MAX_CLIP, T.len) : 0, playing: playing ? (playing.loopMs ? Math.min(MAX_CLIP, Math.max(1, playing.loopMs / 1000)) : -1) : 0};
  }
  // Scene's Save picture or video > Add to my video: what to add, and to which video
  async function addDialog(kind0) {
    const k = K(), ch = sceneChoices();
    let videos = [];
    try { videos = (await api("/api/studio/edit/list")).videos || []; } catch {}
    const last = V().lastId, rep = V().replacing;
    const opts = [];
    if (ch.playing) opts.push(["playing", ch.playing > 0 ? `What's playing, one loop (${ch.playing.toFixed(1)} s)` : "What's playing"]);
    if (ch.timeline) opts.push(["timeline", `The timeline, played once (${ch.timeline} s)`]);
    opts.push(["still", "This picture, held still"]);
    const pick = kind0 && opts.some(o => o[0] === kind0) ? kind0 : opts[0][0];
    const vidOpts = videos.map(v => `<option value="${v.id}"${v.id === (rep?.id || last) ? " selected" : ""}>${esc(v.name)}</option>`).join("") + `<option value="">A new video</option>`;
    k.dialog("Add to my video", k.field("What to add", `<select id="veAWhat">${opts.map(([v, t]) => `<option value="${v}"${v === pick ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`)
      + `<div id="veALen"${pick === "playing" && ch.playing < 0 ? "" : " hidden"}>${k.field("Length", `<select id="veALenS">${[5, 10, 15, 20, 30, 45, 60].map(n => `<option value="${n}"${n === 10 ? " selected" : ""}>${n} s</option>`).join("")}</select>`)}</div>`
      + `<div id="veAStill"${pick === "still" ? "" : " hidden"}>${k.field("Held for", `<select id="veAStillS">${[2, 3, 4, 5, 6, 8, 10].map(n => `<option value="${n}"${n === 4 ? " selected" : ""}>${n} s</option>`).join("")}</select>`)}</div>`
      + (rep ? `<p class="hint">This takes the place of “${esc(rep.name || "the clip")}” in ${esc(videos.find(v => v.id === rep.id)?.name || "your video")}, which then opens again.</p>`
        : k.field("Add it to", `<select id="veAVid">${vidOpts}</select>`) + `<p class="hint">It goes at the end of the video. Open the video afterwards to move or trim it.</p>`)
      + `<div class="sc-dlg-end">${rep ? `<button type="button" class="btn" id="veAKeep" title="Keep the old clip and add this at the end">Add it as a new clip</button>` : ""}<button type="button" class="btn primary" id="veAGo">${rep ? "Put it back" : "Add to my video"}</button></div>`, box => {
      const what = box.querySelector("#veAWhat");
      what.onchange = () => { box.querySelector("#veALen").hidden = !(what.value === "playing" && ch.playing < 0); box.querySelector("#veAStill").hidden = what.value !== "still"; };
      const go = asNew => {
        const o = {what: what.value, secs: what.value === "still" ? +box.querySelector("#veAStillS").value : what.value === "playing" ? (ch.playing > 0 ? ch.playing : +box.querySelector("#veALenS").value) : ch.timeline,
          id: rep && !asNew ? rep.id : box.querySelector("#veAVid")?.value ?? (rep ? rep.id : ""), replace: rep && !asNew ? rep.clip : ""};
        if (rep) V().replacing = null;
        k.closeDialog();
        addFromScene(o);
      };
      box.querySelector("#veAGo").onclick = () => go(false);
      box.querySelector("#veAKeep") && (box.querySelector("#veAKeep").onclick = () => go(true));
    });
  }

  // (E32) a finished music video at the end of one of the player's videos, or a new one
  async function addMusicVideo({mv, name}) {
    const k = K();
    let videos = [];
    try { videos = (await api("/api/studio/edit/list")).videos || []; } catch {}
    const last = V().lastId;
    let fresh = "";   // (a new video already made for this, if what follows failed: tried again into it)
    k.dialog("Add it to a video", k.field("Add it to", `<select id="veMVid">${videos.map(v => `<option value="${v.id}"${v.id === last ? " selected" : ""}>${esc(v.name)}</option>`).join("")}<option value="">A new video</option></select>`)
      + `<p class="hint">It goes at the end of the video. Open the video afterwards to move or trim it.</p><div class="sc-dlg-end"><button type="button" class="btn primary" id="veMGo">Add it</button></div>`, box => {
      box.querySelector("#veMGo").onclick = async e => {
        const btn = e.currentTarget;
        let id = box.querySelector("#veMVid").value;
        btn.disabled = true; btn.textContent = "Adding…";
        try {
          id ||= fresh ||= (await api("/api/studio/edit/save", {project: newProject()})).id;
          const r = await api("/api/studio/edit/mv", {id, mv}), p = (await api(`/api/studio/edit/project?id=${id}`)).project;
          const len = Math.round(1000 * await V().probe(`/api/studio/edit/media?id=${id}&m=${r.m}`, "video")) / 1000;
          if (p.clips.length >= 200) throw new Error("a video can have up to 200 clips, so remove one first");
          if (p.clips.reduce((n, c) => n + V().lenOf(c), 0) + len > 600.5) throw new Error("a video can be up to 10 minutes long, so remove or shorten a clip first");
          p.clips.push({id: rid(), kind: "mv", m: r.m, name: String(r.name || name || "Music video").slice(0, 120), len, in: 0, out: len, cam: "none", vol: 1, sound: true, join: {...p.join}});
          await api("/api/studio/edit/save", {id, project: p});
          if (box.isConnected) k.closeDialog();
          toast(`Added to ${p.name}`, false, 8000, {action: {label: "Open the video", run: () => V().open({id})}});
        } catch (err) { toast(couldnt("add it to a video", err), true); btn.disabled = false; btn.textContent = "Add it"; }
      };
    });
  }

  // a second, full-size view of the scene with the same Sims and pieces as Scene's own; Scene's actors are given its
  // slots while it's in use (put back by the answer's done())
  async function secondView(W, H) {
    const k = K(), S = k.S, have = k.shown(), its = k.drawnItems();
    if (!have.length && !its.length) throw new Error("the scene is empty");
    const ids = new Set(), walk = o => { if (Array.isArray(o)) o.forEach(walk); else if (o && typeof o === "object") for (const [key, val] of Object.entries(o)) {
      if (key === "tex" || key === "coat") (Array.isArray(val) ? val.flat(2) : [val]).forEach(t => typeof t === "string" ? ids.add(t) : walk(t)); else if (key !== "pos" && key !== "uv" && key !== "tri") walk(val); } };
    walk([have.map(a => a.stage), its.map(it => it.stage)]);
    await Promise.all([...ids].map(f3dTex));
    const big = document.createElement("canvas");
    let lost = false, ready;
    big.addEventListener("webglcontextlost", () => { lost = true; });
    const isReady = new Promise(r => { ready = r; });
    const view = S3View(big, [...have.map(a => a.stage), ...its.map(it => it.stage)], {backdrop: k.backdropOf, size: [W, H], onReady: () => ready(), shadows: () => !S.scene.noshadows,
      ghost: q => q < have.length ? k.ghostOfActor(have[q]) : null, places: [...have.map(a => a.rec.place), ...its.map(it => it.rec.place)], lot: k.lotView, gaps: k.hiddenTubs, wide: k.lotWide});
    if (!view) throw new Error("3D isn't available");
    k.lensDraw(view);
    k.heldFollow(view, q => { const j = have[q] ? its.indexOf(have[q].held) : -1; return j >= 0 ? have.length + j : undefined; }, it => { const j = its.indexOf(it); return j >= 0 ? have.length + j : undefined; });
    await Promise.race([isReady, wait(6000)]);
    const slots = new Map([...S.actors, ...S.items].map(o => [o, o.slot]));
    const sceneView = S.view;
    return {
      view, canvas: big, have, its, get lost() { return lost; },
      use() {   // (Scene draws into this view from now on)
        have.forEach((a, q) => { a.slot = q; }); its.forEach((it, j) => { it.slot = have.length + j; });
        S.view = view;
        if (k.lightUp) k.lightUp(view); else view.setLights?.(k.lights());
        have.forEach((a, q) => {   // (everyone as they are in the scene now)
          if (a.shown) { if (a.shown.face) view.express(a.shown.face, q); view.poseActor(q, a.shown.bones); return; }
          if (a.sk) { view.poseActor(q, k.M.bonesOf(a.sk, k.M.world(a.sk))); k.express(a); }
        });
      },
      done() {
        S.view = sceneView;
        for (const [o, s] of slots) o.slot = s;
        try { view.close(); } catch {}
      },
    };
  }
  // a frame of the second view with the scene's effects and captions (a bubble points at its Sim's head), always
  // copied onto a 2D canvas: a VideoFrame taken straight from the 3D canvas can hold an older picture where the page
  // isn't on screen (the first clips tried came out still)
  function frameOf(two, fx) {
    const k = K();
    if (!fx) { const g = (two.copy ||= Object.assign(document.createElement("canvas"), {width: two.canvas.width, height: two.canvas.height})).getContext("2d"); g.drawImage(two.canvas, 0, 0); return two.copy; }
    k.compose(two.canvas, fx.ctx, fx.cv.width, fx.cv.height, {headShare: g => {
      const q = two.have.findIndex(a => a.rec.guid === g), a = two.have[q];
      if (q < 0 || !a?.sk || a.sk.at.head === undefined) return null;
      const b = a.shown?.bones?.[a.sk.num[a.sk.at.head]] || k.M.bonesOf(a.sk, k.M.world(a.sk))[a.sk.num[a.sk.at.head]], p = b && two.view.project([b.t[0], b.t[1], b.t[2] + 0.12], q);
      return p ? {x: p.x / fx.cv.width, y: p.y / fx.cv.height} : null;
    }});
    return fx.cv;
  }
  // the timeline's sounds (each Sim's, and the scene's music at its volume) mixed for len seconds, as Scene plays them
  async function timelineSound(len) {
    const k = K(), S = k.S, who = S.actors.filter(a => a.slot !== undefined && a.sk);
    const bufs = await k.soundsReady(who);
    if (!bufs.size) return null;
    const ctx = new OfflineAudioContext(2, Math.max(1, Math.round(len * 48000)), 48000);
    const put = (buf, at, vol) => {
      if (!buf || at >= len) return;
      const n = ctx.createBufferSource(), g = ctx.createGain(); n.buffer = buf; g.gain.value = vol;
      n.connect(g); g.connect(ctx.destination);
      n.start(Math.max(0, at), Math.max(0, -at));
    };
    for (const a of who) if (a.rec.sound) put(bufs.get(a.rec.sound.src), a.rec.sound.at, 1);
    if (S.scene.music) put(bufs.get(S.scene.music.src), S.scene.music.at, S.scene.music.vol ?? 0.8);
    return ctx.startRendering();
  }

  // draws the chosen thing into a clip of video o.id (a new video when ""), then opens the editor on it.
  // o = {what: "timeline" | "playing" | "still", secs, id, replace (the clip it takes the place of, or ""), at (where it
  // goes in the video's list of clips; the end when not given)}
  let drawing = false;   // (one at a time: a second run would take the first one's clock and view for Scene's own)
  async function addFromScene(o) {
    if (drawing) { toast("Wait a moment: a clip is still being drawn."); return null; }
    drawing = true;
    try { return await addNow(o); } finally { drawing = false; }
  }
  async function addNow(o) {
    const k = K(), S = k.S, job = {off: false};
    if (!S.view) return toast("Couldn't add it to your video: Scene isn't drawing. Try again.", true);
    if (o.what !== "still" && (typeof VideoEncoder === "undefined" || !await X().h264(CLIP_W, CLIP_H, FPS))) return toast("Couldn't add it to your video: this window can't make video. You can still add a picture.", true);
    if (o.what !== "still" && !await k.spaceFor(Math.ceil(o.secs * 2) + 20, "this clip")) return;
    // the busy box: progress and Stop
    const box = document.createElement("div");
    box.className = "sc-busy ve-busy"; box.setAttribute("role", "status");
    box.innerHTML = `<div id="veBProg">${progHtml(0, "Getting the Sims ready")}</div><button type="button" class="btn small" id="veBStop">Stop</button>`;
    ($("#scStage") || document.body).appendChild(box);
    box.querySelector("#veBStop").onclick = () => { job.off = true; };
    const say = (pct, text) => { const e = box.querySelector("#veBProg"); if (e) e.innerHTML = progHtml(pct, text); };
    let vid = o.id, m = "", two = null, clock = null, ctxWas = null, enc = null, gameFront = null;
    S.veDrawing = true;   // (Scene doesn't rebuild its view meanwhile: a resize waits)
    try {
      if (!vid) vid = (await api("/api/studio/edit/save", {project: newProject()})).id;
      const P = (await api(`/api/studio/edit/project?id=${vid}`)).project;
      const used = P.clips.reduce((n, c) => n + (c.id === o.replace ? 0 : V().lenOf(c)), 0);
      if (!o.replace && P.clips.length >= 200) throw new Error("a video can have up to 200 clips, so remove one first");
      if (used + o.secs > 600.5) throw new Error("a video can be up to 10 minutes long, so remove or shorten a clip first");
      const name = (k.sceneTitle() || "Scene").slice(0, 80), doc = k.sceneDoc();
      let clip;
      if (o.what === "still") {
        two = await secondView(CLIP_W, CLIP_H);
        two.use();
        const c = k.camUsual(two.view);
        two.view.draw(c.yaw, -c.pitch * k.deg, c.zoom, c.lift, c.pan);
        const fx = k.fxOn() ? (cv => ({cv, ctx: cv.getContext("2d")}))(Object.assign(document.createElement("canvas"), {width: CLIP_W, height: CLIP_H})) : null;
        const src = frameOf(two, fx), out = Object.assign(document.createElement("canvas"), {width: CLIP_W, height: CLIP_H});
        out.getContext("2d").drawImage(src, 0, 0);
        two.done(); two = null;
        const blob = await new Promise(r => out.toBlob(r, "image/jpeg", 0.92));
        if (!blob) throw new Error("the picture came out empty");
        const data = X().b64(new Uint8Array(await blob.arrayBuffer()));
        m = (await api("/api/studio/edit/picture", {id: vid, data})).m;
        clip = {id: rid(), kind: "pic", m, name, len: 60, in: 0, out: o.secs, cam: "in", vol: 1, sound: false};   // (a picture's len is the most it can be made)
      } else {
        const secs = Math.min(MAX_CLIP, Math.max(0.5, o.secs)), N = Math.max(1, Math.round(secs * FPS));
        // the sound first: the timeline's, mixed (what's playing has none of its own)
        say(0, "Getting the sounds ready");
        const pcm = o.what === "timeline" ? await timelineSound(secs) : null;
        const snd = pcm ? await X().aacFrom(pcm) : null;
        if (job.off) return say(0, "Stopped");
        const head = X().head(), mdatAt = X().ftyp().length;
        const started = await api("/api/studio/edit/media", {id: vid, op: "start", data: X().b64(head)});
        m = started.m;
        const send = b => api("/api/studio/edit/media", {id: vid, m, ...b});
        let at = head.length;
        if (snd) at = await sendBytes(send, snd.data, at);
        const video0 = at;
        enc = encoder(await X().h264(CLIP_W, CLIP_H, FPS));
        say(0, "Getting the Sims ready");
        two = await secondView(CLIP_W, CLIP_H);
        const fx = k.fxOn() ? (cv => ({cv, ctx: cv.getContext("2d")}))(Object.assign(document.createElement("canvas"), {width: CLIP_W, height: CLIP_H})) : null;
        // Scene plays it on the step clock, into the second view; its sounds stay quiet meanwhile
        if (o.what === "timeline") { k.stopPlay(); S.time = 0; }
        ctxWas = k.S && window.StudioScene.sound.ctx;
        try { await ctxWas?.suspend(); } catch {}
        two.use();
        gameFront = S.gameFront; S.gameFront = false;
        clock = stepClock();
        if (o.what === "timeline") {
          const T = k.tl(), loop = T.loop; T.loop = true;   // (looped, so the last frame isn't its end)
          k.playTimeline(false);
          await clock.settle();
          for (let tries = 0; !clock.queued && tries < 100; tries++) await wait(20);
          T.loop = loop;
        } else {
          for (let tries = 0; !clock.queued && tries < 50; tries++) await clock.realFrame();   // (Scene's next frame comes to this clock)
        }
        if (!S.playing) throw new Error("it stopped before it could be drawn");
        const t0 = Date.now();
        let f = 0;
        for (; f < N; f++) {
          if (job.off) break;
          if (two.lost) throw new Error("the 3D picture was lost");
          await clock.settle();
          S.gameFront = false;   // (Scene stops drawing while the game is in front: never while a clip is drawn)
          clock.run(f ? 1000 / FPS : 0);
          if (!S.playing) break;   // (it ended: the clip is as long as it played)
          await enc.add(frameOf(two, fx), f);
          if (enc.pendBytes >= PIECE) at = await sendBytes(send, enc.take(), at);
          if (f % 10 === 0) {
            const rate = (Date.now() - t0) / 1000 / (f + 1), left = Math.round((N - f) * rate);
            say(100 * f / N, `Drawing the clip: ${fmt(f / FPS)} of ${fmt(secs)}${f > 20 && left > 5 ? `, about ${left < 90 ? left + " seconds" : Math.round(left / 60) + " minutes"} left` : ""}`);
          }
        }
        clock.restore(); clock = null;
        if (o.what === "timeline") k.stopPlay();
        two.done(); two = null;
        try { await ctxWas?.resume(); } catch {}
        if (job.off || f < 3) { await send({op: "drop"}).catch(() => {}); m = ""; if (!job.off) throw new Error("it played for less than a tenth of a second"); return null; }
        await enc.enc.flush();
        if (enc.err) throw enc.err;
        at = await sendBytes(send, enc.take(), at);
        say(100, "Finishing the clip");
        const sound = snd ? {ts: snd.ts, sizes: snd.sizes, durs: X().runs(snd.durs), stsd: snd.stsd, elst: snd.elst} : null;
        const {moov, mdatEnd} = X().moovFor({W: CLIP_W, H: CLIP_H, fps: FPS, durMs: Math.round(f * 1000 / FPS), sizes: enc.sizes, keys: enc.keys, video0, avcC: enc.avcC, sound, mdatAt});
        await send({op: "add", at: mdatEnd, data: X().b64(moov)});
        await send({op: "patch", at: mdatAt + 8, data: X().b64(X().u64(mdatEnd - mdatAt))});
        await send({op: "end"});
        const len = Math.round(f / FPS * 1000) / 1000;
        clip = {id: rid(), kind: "scene", m, name, len, in: 0, out: len, cam: "none", vol: 1, sound: !!snd};
        await api("/api/studio/edit/scene", {id: vid, m, scene: doc}).catch(() => {});   // (Change it in Scene opens this)
      }
      // into the video: at the end, or in place of the clip it was made again for
      const p = JSON.parse(JSON.stringify(P));
      const j = o.replace ? p.clips.findIndex(c => c.id === o.replace) : -1;
      if (j >= 0) {
        const was = p.clips[j];
        p.clips[j] = {...was, kind: clip.kind, m: clip.m, name: clip.name, len: clip.len, in: 0, out: clip.out, sound: clip.sound};
        delete p.clips[j].vary;   // (its moments were the old clip's)
      } else {
        if (p.clips.length >= 200) throw new Error("a video can have up to 200 clips");
        p.clips.splice(Number.isInteger(o.at) ? Math.max(0, Math.min(p.clips.length, o.at)) : p.clips.length, 0, {...clip, join: {...p.join}});
      }
      await api("/api/studio/edit/save", {id: vid, project: p});
      box.remove();
      if (j >= 0) { toast(`Changed in ${p.name}`); V().open({id: vid}); }   // (made again from the editor: back to it)
      else toast(`Added to ${p.name}`, false, 8000, {action: {label: "Open the video", run: () => V().open({id: vid})}});
      return {id: vid, m};
    } catch (e) {
      if (m && o.what !== "still") await api("/api/studio/edit/media", {id: vid, op: "drop", m}).catch(() => {});
      toast(couldnt("add it to your video", e), true);
      return null;
    } finally {
      if (clock) clock.restore();
      if (enc) { try { enc.enc.close(); } catch {} }
      S.veDrawing = false;
      if (gameFront !== null) S.gameFront = gameFront;   // (as it was, a failed clip too)
      if (two) two.done();
      try { await ctxWas?.resume(); } catch {}
      box.remove();
      k.refresh();
    }
  }
  // (phase 3.4) Add to my video from the tracker's own 3D view (Faces' and Babies' bigger view): canvas is a WebGL
  // canvas kept drawn (preserveDrawingBuffer) by its own requestAnimationFrame loop. secs > 0 draws that many seconds
  // of its animation on the step clock, as Scene's clips are; otherwise a still picture held for hold seconds. Fitted
  // into the clip's 1920×1080 frame on black, and put at the end of the video (id, or a new one). Gives {id, name},
  // null when stopped; throws with what went wrong.
  async function addFromCanvas({canvas, secs = 0, hold = 4, id = "", name = "", say = () => {}, job = {off: false}}) {
    if (drawing) throw new Error("a clip is still being drawn");
    drawing = true;
    let vid = id, m = "", clock = null, enc = null;
    const moving = secs > 0;
    try {
      if (moving && (typeof VideoEncoder === "undefined" || !await X().h264(CLIP_W, CLIP_H, FPS))) throw new Error("this window can't make video. A still picture still works");
      if (!vid) vid = (await api("/api/studio/edit/save", {project: newProject()})).id;
      const P = (await api(`/api/studio/edit/project?id=${vid}`)).project, len = moving ? Math.min(MAX_CLIP, secs) : hold;
      if (P.clips.length >= 200) throw new Error("a video can have up to 200 clips, so remove one first");
      if (P.clips.reduce((n, c) => n + V().lenOf(c), 0) + len > 600.5) throw new Error("a video can be up to 10 minutes long, so remove or shorten a clip first");
      const out = Object.assign(document.createElement("canvas"), {width: CLIP_W, height: CLIP_H}), cx = out.getContext("2d");
      const fit = () => {
        const k = Math.min(CLIP_W / canvas.width, CLIP_H / canvas.height), w = canvas.width * k, h = canvas.height * k;
        cx.fillStyle = "#000"; cx.fillRect(0, 0, CLIP_W, CLIP_H); cx.imageSmoothingQuality = "high";
        cx.drawImage(canvas, (CLIP_W - w) / 2, (CLIP_H - h) / 2, w, h);
        return out;
      };
      let clip;
      if (!moving) {
        fit();
        const blob = await new Promise(r => out.toBlob(r, "image/jpeg", 0.92));
        if (!blob) throw new Error("the picture came out empty");
        m = (await api("/api/studio/edit/picture", {id: vid, data: X().b64(new Uint8Array(await blob.arrayBuffer()))})).m;
        clip = {id: rid(), kind: "pic", m, name, len: 60, in: 0, out: len, cam: "in", vol: 1, sound: false};
      } else {
        const N = Math.max(1, Math.round(len * FPS)), head = X().head(), mdatAt = X().ftyp().length;
        m = (await api("/api/studio/edit/media", {id: vid, op: "start", data: X().b64(head)})).m;
        const send = b => api("/api/studio/edit/media", {id: vid, m, ...b});
        let at = head.length;
        const video0 = at;
        enc = encoder(await X().h264(CLIP_W, CLIP_H, FPS));
        clock = stepClock();
        for (let tries = 0; !clock.queued && tries < 50; tries++) await clock.realFrame();   // (the view's next frame comes to this clock)
        if (!clock.queued) throw new Error("the animation isn't playing");
        let f = 0;
        for (; f < N && !job.off; f++) {
          await clock.settle();
          clock.run(f ? 1000 / FPS : 0);
          await enc.add(fit(), f);
          if (enc.pendBytes >= PIECE) at = await sendBytes(send, enc.take(), at);
          if (f % 10 === 0) say(100 * f / N);
        }
        clock.restore(); clock = null;
        if (job.off) { await send({op: "drop"}).catch(() => {}); m = ""; return null; }
        await enc.enc.flush();
        if (enc.err) throw enc.err;
        at = await sendBytes(send, enc.take(), at);
        const {moov, mdatEnd} = X().moovFor({W: CLIP_W, H: CLIP_H, fps: FPS, durMs: Math.round(f * 1000 / FPS), sizes: enc.sizes, keys: enc.keys, video0, avcC: enc.avcC, sound: null, mdatAt});
        await send({op: "add", at: mdatEnd, data: X().b64(moov)});
        await send({op: "patch", at: mdatAt + 8, data: X().b64(X().u64(mdatEnd - mdatAt))});
        await send({op: "end"});
        const l = Math.round(f / FPS * 1000) / 1000;
        clip = {id: rid(), kind: "vid", m, name, len: l, in: 0, out: l, cam: "none", vol: 1, sound: false};
      }
      const p = JSON.parse(JSON.stringify(P));
      p.clips.push({...clip, join: {...p.join}});
      await api("/api/studio/edit/save", {id: vid, project: p});
      m = "";
      return {id: vid, name: p.name};
    } catch (e) {
      if (m && moving) await api("/api/studio/edit/media", {id: vid, op: "drop", m}).catch(() => {});
      throw e;
    } finally {
      if (clock) clock.restore();
      if (enc) { try { enc.enc.close(); } catch {} }
      drawing = false;
    }
  }
  const newProject = () => ({v: 1, name: "My video", join: {k: "xfade", d: 0.5}, start: "fade", end: "fade", size: "1080", clips: [], titles: [], sounds: []});

  // Add… > Saved scenes: the editor goes, the scene opens in Scene, and its timeline (or a still picture of it, when
  // the timeline is empty) is added to the video; then the editor comes back
  async function fromSavedScene(id, sceneId, at) {
    const k = K();
    V().close?.();
    let doc;
    try {
      doc = await api(`/api/studio/scene?id=${encodeURIComponent(sceneId)}`);
      doc = doc.scene || doc;
    } catch (e) { toast(couldnt("open that scene", e), true); return V().open({id}); }
    const S = k.S, prev = S.scene && (S.scene.sims.length || S.scene.items.length) ? {doc: k.sceneDoc(), id: S.id} : null;   // (put back afterwards)
    if (!await k.openDoc(doc, sceneId)) return V().open({id});
    // its Sims drawn first
    for (let t = 0; t < 100 && k.S.actors.some(a => !a.sk && !a.rec.hidden); t++) await wait(100);
    await wait(300);
    const ch = sceneChoices();
    const got = await addFromScene(ch.timeline ? {what: "timeline", secs: ch.timeline, id, replace: "", at} : {what: "still", secs: 4, id, replace: "", at});
    if (prev && got) await k.openDoc(prev.doc, prev.id);   // (the scene that was open in Scene, as it was)
    else if (prev) toast("Opened the saved scene.", false, 0, {action: {label: "Back to the last one", run: () => k.openDoc(prev.doc, prev.id)}});
    if (got) V().open({id});
  }

  // ---------------------------------------------------------------- 2. Make the video
  // the frames of a video clip, read in order (WebCodecs and mp4box.js): frame(t) answers the frame shown at t
  // the decoder's settings for a file's video track, and how far the file says to turn its picture (a phone held
  // upright saves its picture on its side with a turn of 90 in the track's matrix; players turn it back)
  function trackConfig(buf, file, tr) {   // (buf: the bytes the file was read from)
    const trak = file.getTrackById(tr.id), entry = trak?.mdia?.minf?.stbl?.stsd?.entries?.[0], bx = entry && (entry.avcC || entry.hvcC || entry.vpcC || entry.av1C);
    const description = bx && K().boxBytes(buf, bx);
    const config = {codec: tr.codec, codedWidth: tr.video.width, codedHeight: tr.video.height, ...(description ? {description} : {})};
    const m = trak?.tkhd?.matrix || tr.matrix || [65536, 0, 0, 0, 65536, 0];
    const turn = ((Math.round(Math.atan2(m[1], m[0]) * 180 / Math.PI / 90) * 90) % 360 + 360) % 360;
    return {config, turn};
  }
  // (1.07) a video file from the PC, read without loading it whole: only its ftyp and moov boxes (where MP4 and MOV
  // files keep their track details) go to mp4box. Answers {secs, sound, turn, w, h, ok, why}
  async function fileInfo(blob) {
    const file = await K().mp4File();
    let info = null, bad = false, at = 0, boxes = 0, short = false;
    file.onReady = i => { info = i; }; file.onError = () => { bad = true; };
    // (mp4box reads boxes in order, and the moov often comes after the video data, so the two are joined into one
    // buffer: only the track details are needed here, never the samples, so their offsets don't matter)
    const parts = [];
    while (at + 8 <= blob.size && boxes++ < 64) {
      const h = new DataView(await blob.slice(at, at + 16).arrayBuffer());
      let size = h.getUint32(0);
      const type = String.fromCharCode(h.getUint8(4), h.getUint8(5), h.getUint8(6), h.getUint8(7));
      if (boxes === 1 && type !== "ftyp") return {ok: false, why: "it isn't an MP4 or MOV video"};
      if (size === 1 && h.byteLength >= 16) size = Number(h.getBigUint64(8)); else if (size === 0) size = blob.size - at;
      if (size < 8) break;
      short ||= at + size > blob.size;   // (2053: a box that goes on past the end of the file)
      if (type === "ftyp" || type === "moov") {
        if (size > 64e6) return {ok: false, why: "its track details are too big to read"};
        parts.push(blob.slice(at, at + size));
        if (type === "moov") break;
      }
      at += size;
    }
    const buf = await new Blob(parts).arrayBuffer();
    if (parts.length) { buf.fileStart = 0; file.appendBuffer(buf); }
    file.flush();
    const tr = info?.videoTracks?.[0];
    const CUT = "it's cut short, so some of its pictures are missing. Try copying or saving it again";
    if (bad || !tr) return {ok: false, why: short ? CUT : "no video could be found in it"};
    const {config, turn} = trackConfig(buf, file, tr);
    let can = false;
    try { can = (await VideoDecoder.isConfigSupported(config)).supported; } catch {}
    if (!can) return {ok: false, why: `this window can't read its kind of video (${String(tr.codec).split(".")[0]}); saved as H.264 it would work`};
    // (2053) cut short after its details, as a download that stopped is: the pictures that aren't there came out black, and nothing said so
    const last = (file.getTrackById(tr.id)?.samples || []).reduce((m, x) => Math.max(m, x.offset + x.size), 0);
    if (last > blob.size) return {ok: false, why: CUT};
    // (2052: one made in pieces, as a browser's recording is, says in its track only how long the first piece is)
    const movie = info.duration / info.timescale || 0, own = tr.duration / tr.timescale || 0, secs = info.isFragmented ? Math.max(own, movie, info.fragment_duration / info.timescale || 0) : own || movie;
    const side = turn % 180 !== 0;
    return {ok: secs > 0, why: secs > 0 ? "" : "it has no length", secs, sound: !!info.audioTracks?.length, turn, w: side ? tr.video.height : tr.video.width, h: side ? tr.video.width : tr.video.height};
  }
  // (1.07) the file sent to the tracker in pieces as a clip's video (answers its name m); say(share) as it goes
  async function uploadFile(id, blob, say, job = {off: false}) {
    const first = new Uint8Array(await blob.slice(0, PIECE).arrayBuffer());
    const {m} = await api("/api/studio/edit/media", {id, op: "start", data: X().b64(first)});
    const send = b => api("/api/studio/edit/media", {id, m, ...b});
    try {
      for (let at = first.length; at < blob.size; at += PIECE) {
        if (job.off) throw new Error("it was stopped");
        const piece = new Uint8Array(await blob.slice(at, Math.min(blob.size, at + PIECE)).arrayBuffer());
        await send({op: "add", at, data: X().b64(piece)});
        say?.(Math.min(1, (at + piece.length) / blob.size));
      }
      await send({op: "end"});
    } catch (e) { await send({op: "drop"}).catch(() => {}); throw e; }
    return m;
  }

  // (Phase 5) a video file read and parsed once, shared by every clip cut from it (a long phone video cut into
  // several clips was read whole again for each)
  async function videoSource(url) {
    const buf = await (await apiRaw(url)).arrayBuffer();   // (D14: a refusal is an error, not a damaged video)
    const file = await K().mp4File();
    let info = null, bad = false;
    file.onReady = i => { info = i; }; file.onError = () => { bad = true; };
    buf.fileStart = 0; file.appendBuffer(buf); file.flush();
    const tr = info?.videoTracks?.[0];
    if (bad || !tr) throw new Error("a clip's video couldn't be read");
    const {config, turn} = trackConfig(buf, file, tr);
    if (!(await VideoDecoder.isConfigSupported(config)).supported) throw new Error("this window can't read a clip's video");
    const trak = file.getTrackById(tr.id), shift = (trak?.edts?.elst?.entries || []).find(e => e.media_time >= 0)?.media_time || 0;
    const samples = [];
    file.onSamples = (_, __, got) => { for (const x of got) samples.push(x); };
    file.setExtractionOptions(tr.id, null, {nbSamples: 1e9}); file.start(); file.flush();
    return {config, turn, tr, samples, shift};
  }
  // one clip's frames, from its file's shared reading (each clip keeps its own decoder, as clips can overlap)
  function frameReader({config, turn, tr, samples, shift}) {
    const ts = x => (x.cts - shift) / x.timescale;
    // (1.07) a turned picture (a phone video) is drawn upright onto a canvas of its own, once per frame
    const upright = turn ? Object.assign(document.createElement("canvas"), turn % 180 ? {width: tr.video.height, height: tr.video.width} : {width: tr.video.width, height: tr.video.height}) : null;
    let shown = null;
    const turned = f => {
      if (!upright || !f) return f;
      if (shown !== f) {
        const g = upright.getContext("2d"), w = f.displayWidth, h = f.displayHeight;
        g.setTransform(1, 0, 0, 1, 0, 0); g.translate(upright.width / 2, upright.height / 2); g.rotate(turn * Math.PI / 180);
        g.drawImage(f, -w / 2, -h / 2, w, h); shown = f;
      }
      return upright;
    };
    // decoded frames, oldest first: only the latest at or before the moment asked for is kept with those after it
    // (the browser's decoder stops giving frames while too many are held)
    const frames = [];
    let next = 0, failed = null, dec = null, nudge = null;
    const poke = () => { const n = nudge; nudge = null; n?.(); };
    const waitDec = () => new Promise(r => { nudge = r; setTimeout(r, 250); });
    const open = from => {
      if (dec) { try { dec.close(); } catch {} }
      for (const f of frames) f.close();
      frames.length = 0;
      dec = new VideoDecoder({output: f => { frames.push(f); poke(); }, error: e => { failed = e; poke(); }});
      dec.addEventListener("dequeue", poke);
      dec.configure(config);
      next = from;
    };
    const keyBefore = t => { let k = 0; for (let i = 0; i < samples.length; i++) { if (samples[i].is_sync && ts(samples[i]) <= t + 1e-6) k = i; if (ts(samples[i]) > t) break; } return k; };
    const prune = t => {
      frames.sort((a, b) => a.timestamp - b.timestamp);
      while (frames.length > 1 && frames[1].timestamp / 1e6 <= t + 0.5 / FPS) frames.shift().close();
    };
    let lastT = -1, flushed = false;
    return {
      async frame(t) {
        if (failed) throw failed;
        // first use, back in time, or far ahead: from the key frame before
        if (!dec || t < lastT - 1e-6 || (frames.length && t < frames[0].timestamp / 1e6 - 0.05) || (next < samples.length && t - ts(samples[Math.max(0, next - 1)]) > 2 && keyBefore(t) > next)) { open(keyBefore(t)); flushed = false; }
        lastT = t;
        for (let guard = 0; !failed && guard < 100000; guard++) {
          prune(t);
          if (frames.length && frames.at(-1).timestamp / 1e6 > t + 0.5 / FPS) break;   // (the one for t is out)
          if (next >= samples.length) { if (!flushed) { flushed = true; await dec.flush().catch(() => {}); prune(t); } break; }
          if (dec.decodeQueueSize > 6) { await waitDec(); continue; }
          const x = samples[next++];
          dec.decode(new EncodedVideoChunk({type: x.is_sync ? "key" : "delta", timestamp: Math.round(1e6 * ts(x)), duration: Math.round(1e6 * x.duration / x.timescale), data: x.data}));
          if (ts(x) > t + 2 / FPS && !frames.some(f => f.timestamp / 1e6 > t)) await waitDec();   // (past it: wait for the frames to come out)
        }
        if (failed) throw failed;
        prune(t);
        return turned(frames[0] || null);
      },
      close() { try { dec?.close(); } catch {} for (const f of frames) f.close(); frames.length = 0; },
    };
  }
  const loadImage = url => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("a picture couldn't be read")); i.src = url; });

  // the whole video's sound: each clip's own, the music and the sounds rows, each at the loudness the editor's preview
  // plays it (its clipGain and soundGain: volumes, joins, fades and the video's own fade in and out), as a curve of 200
  // steps a second
  async function mixSound(id, P, lay, total, job) {
    const n = Math.max(1, Math.round(total * 48000)), ctx = new OfflineAudioContext(2, n, 48000);
    const dec = new OfflineAudioContext(2, 1, 48000), RATE = 200;
    let any = false;
    const bufs = new Map();   // (Phase 5) each file's sound decoded once, shared by the clips cut from it
    const bufOf = url => {
      if (!bufs.has(url)) bufs.set(url, (async () => { let r; try { r = await apiRaw(url); } catch { throw new Error("a sound couldn't be fetched"); } return dec.decodeAudioData(await r.arrayBuffer()); })());
      return bufs.get(url);
    };
    const play = (buf, from, dur, offset, gainAt, rate = 1) => {   // (rate: a clip slowed or sped up, its sound with it)
      if (!(dur > 0.01) || from >= total) return;
      dur = Math.min(dur, total - from);
      const src = ctx.createBufferSource(), g = ctx.createGain(); src.buffer = buf; src.playbackRate.value = rate;
      src.connect(g); g.connect(ctx.destination);
      const steps = Math.max(2, Math.ceil(dur * RATE) + 1), curve = new Float32Array(steps);
      for (let k = 0; k < steps; k++) curve[k] = gainAt(from + Math.min(dur, k / RATE) - (k === steps - 1 ? 1e-4 : 0));
      g.gain.setValueAtTime(curve[0], from);
      g.gain.setValueCurveAtTime(curve, from, dur);
      src.start(from, Math.max(0, offset), dur * rate);
      any = true;
    };
    for (const [k, it] of lay.clips.entries()) {
      const c = it.c;
      if (job.off) return null;
      const parts = [[c, it.len, t => V().clipGain(P, k, t, lay)]];
      if (c.pair) parts.push([c.pair, Math.min(it.len, V().lenOf(c.pair)), t => V().pairGain(P, k, t, lay)]);   // (8.45: the one shown with it)
      for (const [q, len, gain] of parts) {
        if (!V().moving(q) || !q.sound || !(q.vol > 0 || q.vary?.length)) continue;
        let buf;
        try { buf = await bufOf(V().mediaUrl(id, q.m)); } catch { continue; }   // (a clip with no sound track)
        play(buf, it.start, len, q.in, gain, V().rateOf(q));
      }
    }
    for (const s of P.sounds) {
      if (job.off) return null;
      if (s.at >= total || !(s.vol > 0 || s.vary?.length)) continue;
      let buf;
      try { buf = await bufOf(K().soundUrl(s.src)); } catch { continue; }
      play(buf, s.at, Math.min(s.dur, Math.max(0, buf.duration - s.in)), s.in, t => V().soundGain(P, s, t, total));
    }
    return any ? ctx.startRendering() : null;
  }

  // the video made as one MP4 through /api/studio/edit/out, carrying on from where a stopped write got to.
  // {id, project, size, name, job: {off}, say(pct, text)} -> the file's name, or null when stopped
  async function make({id, project, size, name, job, say}) {
    const P = project, [W, H] = SIZES[size || P.size] || SIZES["1080"];
    const lay = V().layout(P), total = lay.total;
    if (!lay.clips.length || total <= 0) throw new Error("the video has no clips");
    const cfg = await X().h264(W, H, FPS);
    if (!cfg) throw new Error("this window can't make H.264 video");
    const N = Math.max(1, Math.round(total * FPS)), send = b => api("/api/studio/edit/out", {id, ...b});
    // the plan this file is made from: a changed video starts again
    const sig = JSON.stringify([W, H, cfg.codec, N, P.clips, P.titles, P.sounds, P.start, P.end]);
    let sigN = 0; for (let i = 0; i < sig.length; i++) sigN = (sigN * 31 + sig.charCodeAt(i)) >>> 0;
    const got = await api(`/api/studio/edit/project?id=${id}`);
    let S0 = got.out?.state, at = got.out?.size || 0;
    if (!(S0 && S0.v === 1 && S0.sig === sigN && S0.w === W && S0.h === H && S0.n === N && S0.at <= at && S0.frames > 0 && S0.frames < N)) S0 = null; else at = S0.at;
    const mdatAt = X().ftyp().length;
    if (!S0) {
      say(0, "Mixing the sound");
      const pcm = await mixSound(id, P, lay, total, job);
      if (job.off) return null;
      const snd = pcm ? await X().aacFrom(pcm) : null;
      const head = X().head();
      await send({op: "start", data: X().b64(head)});
      at = head.length;
      say(0, "Writing the sound");
      if (snd) at = await sendBytes(send, snd.data, at);
      S0 = {v: 1, sig: sigN, w: W, h: H, n: N, frames: 0, at, video0: at, sizes: [], keys: [], avcC: [],
            sound: snd ? {ts: snd.ts, sizes: snd.sizes, durs: X().runs(snd.durs), stsd: Array.from(snd.stsd), elst: snd.elst} : null};
      await send({op: "add", at, data: "", state: S0});
    }
    const state = S0, first = state.frames;
    const enc = encoder(cfg, first);
    enc.sizes.push(...state.sizes); enc.keys.push(...state.keys); if (state.avcC.length) enc.avcC = Uint8Array.from(state.avcC);
    let sent = first; job.kept = first / N;
    const flush = async () => {
      if (!enc.pend.length) return;
      const n = enc.pend.length, data = enc.take();
      const s2 = {...state, frames: sent + n, at: at + data.length, sizes: enc.sizes.slice(0, sent + n), keys: enc.keys.filter(x => x <= sent + n), avcC: Array.from(enc.avcC || [])};
      at = await sendBytes(send, data, at, {state: s2});
      sent += n; job.kept = sent / N;   // (plan 137: how much a stopped one can carry on from)
    };
    // what each clip shows: its video's frames, its picture, or nothing (a card is drawn by drawAt)
    const readers = new Map(), pics = new Map(), sources = new Map();   // (sources: each video file's one reading, by its media id)
    const need = async c => {
      if (c.kind === "pic" && !pics.has(c.m)) pics.set(c.m, await loadImage(V().mediaUrl(id, c.m)));
      if (V().moving(c) && !readers.has(c.id)) {
        if (!sources.has(c.m)) sources.set(c.m, videoSource(V().mediaUrl(id, c.m)));
        readers.set(c.id, frameReader(await sources.get(c.m)));
      }
    };
    const cv = Object.assign(document.createElement("canvas"), {width: W, height: H}), ctx = cv.getContext("2d");
    const t0 = Date.now();
    try {
      for (let f = first; f < N; f++) {
        if (job.off) break;
        const t = f / FPS, live = lay.clips.filter(it => t >= it.start - 1e-6 && t < it.end + 1e-6);
        const shown = new Map();
        for (const it of live) for (const c of it.c.pair ? [it.c, it.c.pair] : [it.c]) {
          await need(c);
          const lt = Math.min(c.in + Math.max(0, t - it.start) * V().rateOf(c), c.out - 1e-3);
          shown.set(c.id, c.kind === "pic" ? pics.get(c.m) : readers.has(c.id) ? await readers.get(c.id).frame(lt) : null);
        }
        const has = (it, cid) => it.c.id === cid || it.c.pair?.id === cid;
        for (const [cid, r] of readers) if (!live.some(it => has(it, cid)) && lay.clips.find(it => has(it, cid))?.end < t) { r.close(); readers.delete(cid); }   // (done with)
        for (const m of sources.keys()) if (!lay.clips.some(it => (it.c.m === m || it.c.pair?.m === m) && it.end >= t)) sources.delete(m);   // (a file no clip still to come uses: let go)
        V().drawAt(ctx, W, H, P, t, c => shown.get(c.id) || null);
        await enc.add(cv, f);
        if (enc.pendBytes >= PIECE) await flush();
        if (f % 15 === 0) {
          const rate = (Date.now() - t0) / 1000 / Math.max(1, f - first + 1), left = Math.round((N - f) * rate);
          say(100 * f / N, `Making the video: ${fmt(t)} of ${fmt(total)}${f - first > 30 && left > 5 ? `, about ${left < 90 ? left + " seconds" : Math.round(left / 60) + " minutes"} left` : ""}`);
        }
      }
      await enc.enc.flush();
      if (enc.err) throw enc.err;
      await flush();
    } finally {
      for (const r of readers.values()) r.close();
      try { enc.enc.close(); } catch {}
    }
    if (job.off) return null;
    say(100, "Finishing the file");
    const {moov, mdatEnd} = X().moovFor({W, H, fps: FPS, durMs: Math.round(total * 1000), sizes: enc.sizes, keys: enc.keys, video0: state.video0, avcC: enc.avcC, sound: state.sound, mdatAt});
    await send({op: "add", at: mdatEnd, data: X().b64(moov)});
    await send({op: "patch", at: mdatAt + 8, data: X().b64(X().u64(mdatEnd - mdatAt))});
    return (await send({op: "end", name: name || P.name})).file;
  }

  window.StudioVideoMake = {addDialog, addMusicVideo, addFromScene, addFromCanvas, fromSavedScene, make, sceneChoices, stepClock, frameReader, fileInfo, uploadFile, mixSound, FPS};
})();
