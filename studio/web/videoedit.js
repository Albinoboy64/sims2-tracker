/* Sims 2 Tracker Studio: the video editor (1.07). A full-window screen over Scene where the player puts clips
   together into one video: scenes drawn with Add to my video, saved scenes, music videos, pictures, title cards,
   titles over the picture, music and sounds, with joins between the clips and slow camera moves.
   - layout(project) and drawAt(...) are the one timing model and the one picture, shared by the preview here and
     by the finished video (videomake.js draws every frame with drawAt), so what plays here is what is made.
   - The plan is kept by the tracker (studio/videoedit.py, /api/studio/edit/*), saved a moment after each change.
   Loaded by Scene (kit.veLoad) after mp4write.js; window.StudioVideos is its whole interface. */
"use strict";
(() => {
  if (window.StudioVideos) return;

  // ---------------------------------------------------------------- the timing model
  const r3 = x => Math.round(x * 1000) / 1000;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const clamp01 = x => clamp(x, 0, 1);
  const rateOf = c => +c.speed || 1;   // (8.45: how fast a clip's own video plays; videoedit/effects.js)
  const lenOf = c => Math.max(0, (+c.out || 0) - (+c.in || 0)) / rateOf(c);
  const OVERLAP = new Set(["xfade", "slide"]), DIP = new Set(["black", "white"]);

  // Each clip's place on the video's clock. A cross-fade or slide into clip i overlaps it with clip i-1 by
  // min(d, half of either clip); a cut or a dip through black or white doesn't overlap. Clip 0's join is ignored.
  function layout(project) {
    const cs = project?.clips || [], o = cs.map((c, i) => {
      if (!i || !OVERLAP.has(c.join?.k)) return 0;
      return Math.max(0, Math.min(+c.join.d || 0, lenOf(cs[i - 1]) / 2, lenOf(c) / 2));
    });
    const clips = [];
    cs.forEach((c, i) => {
      const len = lenOf(c), start = i ? clips[i - 1].start + clips[i - 1].len - o[i] : 0;
      clips.push({c, i, start, end: start + len, len, inO: o[i], outO: o[i + 1] || 0});
    });
    return {total: clips.length ? clips.at(-1).end : 0, clips};
  }
  // how far through a dip to black or white clip x is at t: {col, a} or null (it fades out over its last
  // min(d/2, its length/2) and the next fades in over its first, each by its own length)
  function dipAt(cs, x, t) {
    let col = "", a = 0;
    const jin = x.i > 0 ? x.c.join : null, jout = cs[x.i + 1]?.c.join;
    if (jin && DIP.has(jin.k)) {
      const f = Math.min(jin.d / 2, x.len / 2);
      if (f > 0 && t - x.start < f) { a = 1 - (t - x.start) / f; col = jin.k; }
    }
    if (jout && DIP.has(jout.k)) {
      const f = Math.min(jout.d / 2, x.len / 2);
      if (f > 0 && x.end - t < f) { const b = 1 - (x.end - t) / f; if (b > a) { a = b; col = jout.k; } }
    }
    return a > 0 ? {col: col === "white" ? "#ffffff" : "#000000", a: clamp01(a)} : null;
  }
  // the whole video's fade in from black (0.5 s) and out to black (1 s)
  function fadeAll(p, total, t) {
    let g = 1;
    if (p.start !== "cut" && t < 0.5) g = Math.min(g, clamp01(t / 0.5));
    if (p.end !== "cut" && total > 0 && t > total - 1) g = Math.min(g, clamp01(total - t));
    return g;
  }
  // how loud a clip's own sound is at t (its volume, the joins and the video's fades), 0..1
  function clipGain(p, i, t, L = layout(p)) {
    const x = L.clips[i];
    if (!x || t < x.start || t >= x.end || !x.c.sound) return 0;
    return volAt(x.c, mediaAt(x, t), 1) * joinGain(p, x, t, L);
  }
  function joinGain(p, x, t, L) {   // (what the joins and the video's fades leave of a clip's sound)
    let g = 1;
    if (x.inO > 0) g *= clamp01((t - x.start) / x.inO);
    if (x.outO > 0) g *= clamp01((x.end - t) / x.outO);
    const d = dipAt(L.clips, x, t);
    if (d) g *= 1 - d.a;
    return g * fadeAll(p, L.total, t);
  }
  // how loud a piece of music or a sound is at t: its volume, 1 s fades at each end if it fades, the video's fades
  function soundGain(p, s, t, total = layout(p).total) {
    if (t < s.at || t >= s.at + s.dur) return 0;
    let g = volAt(s, s.in + t - s.at, 0.8);
    if (s.fade !== false) { const f = Math.min(1, s.dur / 2); g *= clamp01(Math.min((t - s.at) / f, (s.at + s.dur - t) / f)); }
    return g * fadeAll(p, total, t);
  }

  // ---------------------------------------------------------------- the picture
  const INK = {white: "#ffffff", black: "#111111", yellow: "#ffd84d", pink: "#ff8fc8", blue: "#7cc4ff"};
  const CARD_BG = {black: "#000000", white: "#f2f2f2", grey: "#55595f", blue: "#1e3a66", green: "#1f5a3a", pink: "#c2577f"};
  const fontOf = (f, px) => f === "film" ? `italic 400 ${px}px Georgia, "Times New Roman", serif` : `${f === "bold" ? 800 : 600} ${px}px "Segoe UI", system-ui, sans-serif`;
  const srcSize = s => [s.videoWidth || s.naturalWidth || s.displayWidth || s.width || 0, s.videoHeight || s.naturalHeight || s.displayHeight || s.height || 0];
  function fitDraw(ctx, src, W, H, cover) {
    const [sw, sh] = srcSize(src);
    if (!sw || !sh) return;
    const k = cover ? Math.max(W / sw, H / sh) : Math.min(W / sw, H / sh), dw = sw * k, dh = sh * k;
    ctx.drawImage(src, (W - dw) / 2, (H - dh) / 2, dw, dh);
  }
  function wrapLines(ctx, text, maxW) {
    const out = [];
    for (const para of String(text || "").split("\n")) {
      let line = "";
      for (const w of para.split(/\s+/).filter(Boolean)) {
        const next = line ? line + " " + w : w;
        if (line && ctx.measureText(next).width > maxW) { out.push(line); line = w; } else line = next;
      }
      if (line) out.push(line);
    }
    return out;
  }
  // a block of words (a first line, a smaller second), laid out from its top; answers its height
  function wordBlock(ctx, W, H, it, o) {
    const a = it.text ? (ctx.font = fontOf(it.font, o.px1), wrapLines(ctx, it.text, o.maxW)) : [];
    const b = o.lines2 || (it.text2 ? (ctx.font = fontOf(it.font, o.px2), wrapLines(ctx, it.text2, o.maxW)) : []);
    const h = a.length * o.px1 * 1.18 + (b.length ? (a.length ? o.px2 * 0.45 : 0) + b.length * o.px2 * 1.22 : 0);
    if (o.measure) return h;
    let y = o.top;
    ctx.textBaseline = "top"; ctx.textAlign = o.align;
    ctx.font = fontOf(it.font, o.px1);
    for (const l of a) { ctx.fillText(l, o.x, y); y += o.px1 * 1.18; }
    if (b.length) {
      if (a.length) y += o.px2 * 0.45;
      ctx.font = fontOf(it.font === "bold" ? "plain" : it.font, o.px2);
      for (const l of b) { ctx.fillText(l, o.x, y); y += o.px2 * 1.22; }
    }
    return h;
  }
  function cardWords(ctx, W, H, c) {
    ctx.fillStyle = inkOf(c.colour);
    const o = {px1: H * 0.095, px2: H * 0.05, maxW: W * 0.84, align: "center", x: W / 2};
    const h = wordBlock(ctx, W, H, c, {...o, measure: true});
    wordBlock(ctx, W, H, c, {...o, top: (H - h) / 2});
  }
  // one clip drawn whole at t: its camera move over its whole span, faded to alpha, moved across by dx
  function clipAt(ctx, W, H, x, t, frameOf, alpha, dx) {
    const c = x.c, lt = mediaAt(x, t), whole = [W, H];
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.translate(dx, 0);
    ctx.beginPath(); ctx.rect(0, 0, W, H); ctx.clip();
    const beside = c.pair && !smallPlace(c.pair.place);   // (8.45: two at once: this one in its own part of the frame)
    ctx.save();
    if (beside) {
      const [bx, by, bw, bh] = halves(c.pair.place, W, H)[0];
      ctx.beginPath(); ctx.rect(bx, by, bw, bh); ctx.clip(); ctx.translate(bx, by); W = bw; H = bh;
    }
    // (eased: slow in, slow out; 8.37: a split clip's halves each take their share of the move, camFrom to camTo)
    const a0 = c.camFrom ?? 0, a1 = c.camTo ?? 1, u = 0.5 - Math.cos(Math.PI * (a0 + (a1 - a0) * clamp01(x.len > 0 ? (t - x.start) / x.len : 0))) / 2;
    const cam = c.cam || "none";
    const s = cam === "in" ? 1 + 0.12 * u : cam === "out" ? 1.12 - 0.12 * u : cam === "left" || cam === "right" ? 1.1 : 1;
    const ox = cam === "left" ? (0.05 - 0.1 * u) * W : cam === "right" ? (-0.05 + 0.1 * u) * W : 0;
    if (s !== 1 || ox) { ctx.translate(W / 2 + ox, H / 2); ctx.scale(s, s); ctx.translate(-W / 2, -H / 2); }
    if (c.kind === "card") {
      ctx.fillStyle = CARD_BG[c.bg] || CARD_BG.black; ctx.fillRect(0, 0, W, H);
      cardWords(ctx, W, H, c);
    } else {
      const src = frameOf ? frameOf(c, lt) : null;
      if (src && srcSize(src)[0]) {
        const [sw, sh] = srcSize(src), odd = c.kind === "vid" && Math.abs(sw / sh - W / H) > 0.1 * (W / H);
        if (!beside && (c.kind === "pic" || odd)) {   // (a picture fits whole, over a blurred, darker copy filling the frame; so
          // does a video file of another shape, such as a phone held upright, rather than losing most of it)
          ctx.filter = `blur(${Math.max(2, Math.round(H / 36))}px) brightness(0.45)`;
          ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(1.08, 1.08); ctx.translate(-W / 2, -H / 2);
          fitDraw(ctx, src, W, H, true);
          ctx.restore();
          ctx.filter = "none";
          fitDraw(ctx, src, W, H, false);
        } else fitDraw(ctx, src, W, H, true);
      }
    }
    ctx.restore();
    if (c.pair) pairDraw(ctx, whole[0], whole[1], c, frameOf ? frameOf(c.pair, mediaAt(x, t, c.pair)) : null);
    ctx.restore();
  }
  function titleAt(ctx, W, H, ti, t) {
    let a = 1;
    if (ti.fade !== false) a = clamp01(Math.min((t - ti.at) / 0.4, (ti.at + ti.dur - t) / 0.4));
    if (a <= 0) return;
    ctx.save();
    ctx.globalAlpha = a;
    ctx.fillStyle = inkOf(ti.colour);
    ctx.shadowColor = dark(inkOf(ti.colour)) ? "rgba(255,255,255,.6)" : "rgba(0,0,0,.65)";
    ctx.shadowBlur = H * 0.014; ctx.shadowOffsetY = H * 0.003;
    const st = ti.style || "low";
    if (st === "low") {
      const o = {px1: H * 0.062, px2: H * 0.04, maxW: W * 0.6, align: "left", x: W * 0.06};
      const h = wordBlock(ctx, W, H, ti, {...o, measure: true});
      wordBlock(ctx, W, H, ti, {...o, top: H * 0.9 - h});
    } else if (st === "top") {
      const o = {px1: H * 0.07, px2: H * 0.042, maxW: W * 0.86, align: "center", x: W / 2};
      wordBlock(ctx, W, H, ti, {...o, top: H * 0.08});
    } else if (st === "roll") {   // (credits: the second line's commas start new lines; the block rolls up over its time)
      const lines2 = String(ti.text2 || "").split(/[,/]/).map(s => s.trim()).filter(Boolean);
      const o = {px1: H * 0.075, px2: H * 0.048, maxW: W * 0.8, align: "center", x: W / 2, lines2};
      const h = wordBlock(ctx, W, H, ti, {...o, measure: true}), u = clamp01((t - ti.at) / ti.dur);
      wordBlock(ctx, W, H, ti, {...o, top: H - (H + h) * u});
    } else {
      const o = {px1: H * 0.105, px2: H * 0.052, maxW: W * 0.86, align: "center", x: W / 2};
      const h = wordBlock(ctx, W, H, ti, {...o, measure: true});
      wordBlock(ctx, W, H, ti, {...o, top: (H - h) / 2});
    }
    ctx.restore();
  }
  // The whole picture at time t, W x H. frameOf(clip, localT) gives a picture (a video, image, canvas, bitmap or
  // VideoFrame) or null; localT = clip.in + (t - its start).
  function drawAt(ctx, W, H, project, t, frameOf) {
    const p = project || {}, L = layout(p), cs = L.clips;
    ctx.save();
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over"; ctx.filter = "none";
    ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H);
    const act = cs.filter(x => t >= x.start && t < x.end);
    if (!act.length && cs.length && t >= L.total) act.push(cs.at(-1));
    if (act.length === 2 && act[1].inO > 0) {
      const [a, b] = act, q = clamp01((t - b.start) / b.inO);
      if (b.c.join?.k === "slide") { clipAt(ctx, W, H, a, t, frameOf, 1, -q * W); clipAt(ctx, W, H, b, t, frameOf, 1, (1 - q) * W); }
      else { clipAt(ctx, W, H, a, t, frameOf, 1, 0); clipAt(ctx, W, H, b, t, frameOf, q, 0); }
    } else if (act.length) {
      const x = act.at(-1);
      clipAt(ctx, W, H, x, t, frameOf, 1, 0);
      const d = dipAt(cs, x, t);
      if (d) { ctx.globalAlpha = d.a; ctx.fillStyle = d.col; ctx.fillRect(0, 0, W, H); ctx.globalAlpha = 1; }
    }
    const f = fadeAll(p, L.total, t);
    if (f < 1) { ctx.globalAlpha = 1 - f; ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H); ctx.globalAlpha = 1; }
    for (const ti of p.titles || []) if (t >= ti.at && t < ti.at + ti.dur) titleAt(ctx, W, H, ti, t);
    ctx.restore();
  }
  const mediaUrl = (id, m) => `/api/studio/edit/media?id=${id}&m=${m}`;
  const soundSrcUrl = src => src.startsWith("own:") ? `/api/studio/mysound?id=${src.slice(4)}`
    : src.startsWith("radio:") ? `/api/studio/radiosong?id=${src.slice(6)}`   // (Phase 5, P9: a song on the game's radio)
    : `/api/studio/sound/${src.split(":")[1]}/${src.split(":")[2]}.wav`;

  // ---------------------------------------------------------------- words
  const KIND_NAME = {scene: "From Scene", mv: "Music video", vid: "Video file", pic: "Picture", card: "Title card"};
  const MOVING = new Set(["scene", "mv", "vid"]), moving = c => MOVING.has(c?.kind);   // (clips with their own video)
  const FILE_MB = 400, FILE_SECS = 600;   // (1.07: a video file from the PC, at most)
  const JOIN_NAME = {cut: "Cut", xfade: "Cross-fade", black: "Through black", white: "Through white", slide: "Slide"};
  const LEN_NAME = {0.25: "quick", 0.5: "half a second", 1: "one second"};
  const CAM_NAME = {none: "Still", in: "Slowly closer", out: "Slowly further away", left: "Slide to the left", right: "Slide to the right"};
  const STYLE_NAME = {low: "Bottom left, like a name on TV", mid: "Big, in the middle", top: "At the top", roll: "Rolling up, like credits"};
  const FONT_NAME = {plain: "Plain", bold: "Bold", film: "Like a film"};
  const COLOUR_NAME = {white: "White", black: "Black", yellow: "Yellow", pink: "Pink", blue: "Blue"};
  const BG_NAME = {black: "Black", white: "White", grey: "Grey", blue: "Blue", green: "Green", pink: "Pink"};
  const tm = (s, tenths) => {
    s = Math.max(0, +s || 0);
    if (tenths) { const d = Math.floor(s * 10 + 1e-6), m = Math.floor(d / 600); return `${m}:${((d % 600) / 10).toFixed(1).padStart(4, "0")}`; }
    const w = Math.round(s), m = Math.floor(w / 60);
    return `${m}:${String(w % 60).padStart(2, "0")}`;
  };
  const secs = s => `${+(+s).toFixed(1)} s`;
  const joinText = j => !j || j.k === "cut" ? "Cut" : `${JOIN_NAME[j.k] || "Cross-fade"}, ${LEN_NAME[j.d] || secs(j.d)}`;
  const why = (e, what) => errWhy(e, what);   // (D13: the page's own wording of a reason)
  const couldntDo = (what, e) => `Couldn't ${what}: ${stopped(why(e, what) || "the tracker didn't say why")}${e?.body?.final ? "" : " Try again."}`;
  const never = text => Object.assign(new Error(text), {body: {final: true}});   // (519) a reason trying again won't change
  const esc2 = s => (typeof esc === "function" ? esc(s) : String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`));
  const hex8 = () => [...crypto.getRandomValues(new Uint8Array(4))].map(b => b.toString(16).padStart(2, "0")).join("");
  const blankProject = name => ({v: 1, name, join: {k: "xfade", d: 0.5}, start: "fade", end: "fade", size: "1080", clips: [], titles: [], sounds: []});

  // ---------------------------------------------------------------- state
  const LABEL = 84;   // (the timeline's row names, in pixels)
  const V = {el: null, open: false, id: "", project: null, out: null, sel: null, t: 0, playing: false, t0: 0, raf: 0,
             undo: [], redo: [], dirty: false, saveT: 0, saving: null, typing: false, pps: 40, drag: null, menu: false,
             pop: null, tour: null, thumbs: new Map(), loadN: 0};
  const M = {vids: new Map(), imgs: new Map(), auds: new Map()};   // (the preview's hidden players)
  const $v = s => V.el?.querySelector(s);
  const thumbUrl = m => { const t = V.thumbs.get(m); return t && t.startsWith("data:") ? t : ""; };
  const P = () => V.project;
  const selItem = () => {
    const s = V.sel, p = P();
    if (!s || !p) return null;
    return (s.k === "clip" ? p.clips : s.k === "title" ? p.titles : p.sounds).find(x => x.id === s.id) || null;
  };
  const newId = () => { const used = new Set([...P().clips, ...P().titles, ...P().sounds].map(x => x.id)); let id; do id = hex8(); while (used.has(id)); return id; };

  // ---------------------------------------------------------------- the screen
  function build() {
    if (V.el) return place();
    const el = V.el = document.createElement("div");
    el.id = "studioVideos"; el.className = "studio-videos"; el.hidden = true; el.tabIndex = -1;
    el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-labelledby", "veNameBtn");
    el.innerHTML = `<header class="sc-top ve-top">`
      + `<button type="button" class="btn small" data-act="scene" title="Back to Scene; the video is kept">Back to Scene</button><span class="ve-sep" aria-hidden="true"></span>`
      + `<h2 class="ve-name"><button type="button" class="ve-namebtn" id="veNameBtn" data-act="rename" title="Rename the video">My video</button> <small id="veState" aria-live="polite"></small></h2>`
      + `<button type="button" class="btn small" data-act="undo" id="veUndo" title="Undo (Ctrl+Z)" aria-keyshortcuts="Control+Z">Undo</button>`
      + `<button type="button" class="btn small" data-act="redo" id="veRedo" title="Redo (Ctrl+Y)" aria-keyshortcuts="Control+Y">Redo</button><span class="ve-sep" aria-hidden="true"></span>`
      + `<button type="button" class="btn small" data-act="add" id="veAdd" title="Add scenes, pictures, titles, music or sounds">Add…</button>`
      + `<button type="button" class="btn small primary" data-act="make" id="veMake" title="Make one MP4 video from it all">Make the video</button>`
      + `<span class="ve-gap"></span>`
      + `<div class="sc-menu"><button type="button" class="btn small sc-menu-btn" data-act="file" id="veFile" aria-haspopup="true" aria-expanded="false" aria-controls="veFilePop" title="New, open, rename or delete a video">File</button>`
      + `<div class="sc-menu-pop ve-filepop" id="veFilePop" hidden><button type="button" class="sc-mi" data-act="new">New video</button><button type="button" class="sc-mi" data-act="openlist">Open a video…</button><button type="button" class="sc-mi" data-act="mvnew">Make a music video…</button>`
      + `<button type="button" class="sc-mi" data-act="rename">Rename…</button><div class="sc-mi-sep"></div><button type="button" class="sc-mi" data-act="delete">Delete this video</button></div></div>`
      + `<button type="button" class="btn small" data-act="help" id="veHelp" title="A short tour of the video editor">Help</button>`
      + `<button type="button" class="btn small" data-studio-guide="videos" title="How to put a video together">Guide</button>`
      + `<button type="button" class="x sc-close" data-act="close" aria-label="Close" title="Close the video editor; the video is kept">×</button></header>`
      + `<div class="ve-body"><main class="ve-view" id="veView"><div class="ve-screen" id="veScreen"><canvas id="veCv" width="640" height="360" role="img" aria-label="The video at the red line"></canvas><div class="ve-empty" id="veEmpty" hidden></div></div>`
      + `<div class="ve-transport"><button type="button" class="btn small" data-act="home" title="Back to the start (Home)" aria-label="Back to the start" aria-keyshortcuts="Home">|&lsaquo;</button>`
      + `<button type="button" class="btn small primary ve-play" data-act="play" id="vePlay" title="Play or pause (Space)" aria-keyshortcuts="Space">Play</button>`
      + `<span class="ve-time" id="veTime">0:00.0 of 0:00</span>`
      + `<button type="button" class="btn small" data-act="full" id="veFull" title="Show the picture on the whole screen">Full screen</button></div></main>`
      + `<aside class="ve-panel" id="vePanel" aria-label="Selected"></aside></div>`
      + `<section class="ve-tl" id="veTl" aria-label="Clips, titles and sound"><div class="ve-tlbar">`
      + `<button type="button" class="btn small" data-act="split" id="veSplit" title="Cut the clip in two at the red line (S)" aria-keyshortcuts="S">Split</button>`
      + `<button type="button" class="btn small" data-act="dup" id="veDup" title="Put a copy just after it">Duplicate</button>`
      + `<button type="button" class="btn small" data-act="remove" id="veRemove" title="Take it out of the video (Delete)" aria-keyshortcuts="Delete">Remove</button>`
      + `<span class="ve-legend" aria-hidden="true"><span><i class="k-scene"></i>From Scene</span><span><i class="k-mv"></i>Music video</span><span><i class="k-vid"></i>Video file</span><span><i class="k-pic"></i>Picture</span><span><i class="k-card"></i>Title card</span><span><i class="k-title"></i>Title</span><span><i class="k-music"></i>Music and sound</span></span>`
      + `<span class="ve-gap"></span><label class="ve-zoom">Zoom <input type="range" id="veZoom" min="8" max="240" step="1" aria-label="Zoom the clips" title="Zoom (Ctrl and the mouse wheel)"></label>`
      + `<button type="button" class="btn small" data-act="whole" id="veWhole" title="Fit the whole video in view">Whole video</button></div>`
      + `<div class="ve-scroll" id="veScroll"><div class="ve-tracks" id="veTracks"><div class="ve-ruler" id="veRuler"></div><div class="ve-rows" id="veRows"></div><div class="ve-head" id="veHead" aria-hidden="true"></div></div></div></section>`
      + `<div class="sc-dialog ve-dialog" id="veDialog" hidden></div><div class="ve-pop" id="veJoinPop" role="dialog" aria-labelledby="veJoinT" hidden></div>`
      + `<div class="ve-tour" id="veTour" role="dialog" aria-labelledby="veTourT" hidden></div><div class="ve-media" id="veMedia" hidden></div>`;
    V.pps = store.get("veZoom", 40);
    $v("#veZoom").value = V.pps;
    wire();
    place();
  }
  // (inside Scene's own element when Scene is open, so Scene leaves the editor's keys alone; else on the page)
  function place() {
    const sc = document.querySelector("#studioScene");
    if (sc && V.el.parentElement !== sc) sc.appendChild(V.el);
    else if (!sc && !V.el.isConnected) document.body.appendChild(V.el);
  }
  function show() {
    place();
    V.el.hidden = false; V.open = true;
    document.body.classList.add("studio-videos-open");
    sizeCanvas();
    V.el.focus({preventScroll: true});
  }
  function hide() {
    pause();
    closePop(); closeMenu(); closeDlg(); tourEnd();
    for (const {el} of M.vids.values()) el.pause();
    for (const {el} of M.auds.values()) el.pause();
    if (document.fullscreenElement && V.el?.contains(document.fullscreenElement)) document.exitFullscreen().catch(() => {});
    if (V.el) V.el.hidden = true;
    V.open = false;
    document.body.classList.remove("studio-videos-open");
    const cv = document.querySelector("#scCv");
    if (cv) cv.focus({preventScroll: true});
  }

  function wire() {
    const el = V.el;
    // (Scene listens on its own element: what happens in the editor stays in the editor)
    for (const ev of ["click", "change", "input", "keyup", "pointerup", "dblclick", "pointerdown"]) el.addEventListener(ev, e => e.stopPropagation());
    el.addEventListener("keydown", onKey);
    // (focus lost with a redrawn button stays in the editor, so a key never reaches Scene behind it)
    el.addEventListener("focusout", () => setTimeout(() => { if (V.open && !el.hidden && (!document.activeElement || document.activeElement === document.body)) el.focus({preventScroll: true}); }, 0));
    el.addEventListener("click", onClick);
    el.addEventListener("pointerdown", e => {
      if (V.menu && !e.target.closest(".sc-menu")) closeMenu();
      if (V.pop && !e.target.closest("#veJoinPop, .ve-join")) closePop();
    });
    const panel = $v("#vePanel");
    panel.addEventListener("input", e => onField(e, false));
    let inking = false;   // (a colour code typed or a swatch: told to the colour box's own listeners, once)
    window.StudioColour?.wire(panel, () => {}, id => {
      const b = panel.querySelector("#" + id);
      if (inking || !b?.dataset.f) return;
      inking = true;
      try { b.dispatchEvent(new Event("input", {bubbles: true})); b.dispatchEvent(new Event("change", {bubbles: true})); } finally { inking = false; }
    });
    panel.addEventListener("change", e => onField(e, true));
    panel.addEventListener("focusout", () => { V.typing = false; });
    $v("#veZoom").addEventListener("input", e => {
      const keep = V.t;
      V.pps = +e.target.value; store.set("veZoom", V.pps);
      drawTl(); placeHead(true, keep);
    });
    const rows = $v("#veRows"), ruler = $v("#veRuler");
    rows.addEventListener("pointerdown", tlDown);
    ruler.addEventListener("pointerdown", tlDown);
    for (const r of [rows, ruler]) {
      r.addEventListener("pointermove", tlMove);
      r.addEventListener("pointerup", tlUp);
      r.addEventListener("pointercancel", tlUp);
    }
    rows.addEventListener("keydown", tlKey);
    editWire();
    rows.addEventListener("focusin", e => {
      const it = e.target.closest?.("[data-ve]");
      if (it && !V.refocus && !V.drag && !(V.many?.size > 1)) { const [k, id] = it.dataset.ve.split(":"); if (k !== "join" && (V.sel?.k !== k || V.sel.id !== id)) select(k, id, false); }   // (8.37: not while several are selected)
    });
    new ResizeObserver(() => { if (V.open) { sizeCanvas(); drawTl(); } }).observe($v("#veScreen"));
    document.addEventListener("fullscreenchange", () => { if (V.el) { $v("#veFull").textContent = document.fullscreenElement ? "Leave full screen" : "Full screen"; sizeCanvas(); } });
  }

  // the canvas: 16:9, as big as fits, at the screen's own sharpness
  function sizeCanvas() {
    const box = $v("#veScreen"), cv = $v("#veCv");
    if (!box || !cv) return;
    const bw = box.clientWidth, bh = box.clientHeight;
    if (!bw || !bh) return;
    const w = Math.min(bw, bh * 16 / 9), h = w * 9 / 16, dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.style.width = Math.round(w) + "px"; cv.style.height = Math.round(h) + "px";
    const W = Math.max(160, Math.min(1920, Math.round(w * dpr))), H = Math.round(W * 9 / 16);
    if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
    draw();
  }

  // ---------------------------------------------------------------- opening, saving, closing
  async function list() {
    const got = await api("/api/studio/edit/list");
    return got.videos || [];
  }
  async function freeName() {
    let names = [];
    try { names = (await list()).map(v => v.name); } catch {}
    for (let n = 1; ; n++) { const name = n === 1 ? "My video" : `My video ${n}`; if (!names.includes(name)) return name; }
  }
  // (plan 260) a new video that nothing was ever put in is used again, rather than another empty one made beside it
  async function blankOne() {
    try {
      for (const v of await list()) {
        if (v.clips || v.file || !/^My video( \d+)?$/.test(v.name)) continue;
        const p = (await api(`/api/studio/edit/project?id=${encodeURIComponent(v.id)}`)).project;
        if (p && !p.clips.length && !p.titles?.length && !p.sounds?.length) return v.id;
      }
    } catch {}
    return "";
  }
  async function newVideo() {
    return await blankOne() || (await api("/api/studio/edit/save", {project: blankProject(await freeName())})).id;
  }
  async function load(id) {
    const n = ++V.loadN;
    const got = await api(`/api/studio/edit/project?id=${encodeURIComponent(id)}`);
    if (n !== V.loadN) return false;
    pause();
    if (V.id !== got.id) { dropMedia(); V.thumbs.clear(); V.undo = []; V.redo = []; V.sel = null; V.t = 0; }
    V.id = got.id; V.project = got.project; V.out = got.out || null; V.dirty = false;
    if (V.sel && !selItem()) V.sel = null;
    V.t = clamp(V.t, 0, layout(V.project).total);
    store.set("veLast", V.id);
    setState("saved");
    renderAll();
    return true;
  }
  async function open({id} = {}) {
    build(); show();
    StudioVideos.replacing = null;
    try {
      await flush();
      let vid = id || "";
      if (!vid) {
        const last = store.get("veLast", "");
        // (plan 260: the last one worked on, else the newest there is; a new one only when there are none)
        try { const all = await list(); vid = (all.find(v => v.id === last) || all.find(v => v.clips) || all[0])?.id || ""; } catch {}
      }
      if (!vid) vid = await newVideo();
      await load(vid);
    } catch (e) {
      toast(couldntDo("open the video", e), true);
      if (!V.project) hide();
    }
  }
  async function close() {
    if (!V.el) return;
    hide();
    await flush();
  }
  function setState(s) {
    V.state = s;
    const el = $v("#veState");
    if (!el) return;
    const total = layout(P()).total;
    el.textContent = `${tm(total)} · ${s === "saved" ? "kept" : s === "saving" ? "keeping…" : "changed"}`;   // (8.37, item 36: the project is kept; Make the video saves the video)
  }
  function schedSave() {
    V.dirty = true; setState("changed");
    clearTimeout(V.saveT);
    V.saveT = setTimeout(() => flush(), 800);
  }
  // the plan sent to the tracker now (waiting for one already on its way); false if it couldn't be kept
  async function flush() {
    clearTimeout(V.saveT); V.saveT = 0;
    while (V.saving) { try { await V.saving; } catch {} }
    if (!V.dirty || !V.id || !V.project) return true;
    const id = V.id;
    V.dirty = false; setState("saving");
    V.saving = api("/api/studio/edit/save", {id, project: V.project});
    try {
      await V.saving;
      if (V.id === id && !V.dirty) setState("saved");
      return true;
    } catch (e) {
      if (V.id === id) { V.dirty = true; setState("changed"); }
      toast(couldntDo("save the video", e), true);
      return false;
    } finally { V.saving = null; }
  }

  // ---------------------------------------------------------------- changes and Undo
  function before() {
    V.undo.push(JSON.stringify(V.project));
    if (V.undo.length > Studio.UNDO) V.undo.shift();
    V.redo = [];
  }
  function changed(panelToo = true, focusF = "") {
    schedSave();
    if (V.sel && !selItem()) V.sel = null;
    if (V.pop) { const i = P().clips.findIndex(c => c.id === V.pop.id); if (i < 1) closePop(); else V.pop.i = i; }   // (8.37)
    const total = layout(P()).total;
    if (V.t > total) V.t = total;
    drawTl(); drawTop(); syncMedia(true); draw();
    if (panelToo) { panel(); if (focusF) $v(`#vePanel [data-f="${focusF}"]`)?.focus({preventScroll: true}); }
  }
  // what the tracker keeps a video to (videoedit.check_project): a change past it isn't made, and says what to do
  function overLimit(p) {
    if (p.clips.length > 200) return "A video can have up to 200 clips: remove one first.";
    if (p.titles.length > 100) return "A video can have up to 100 titles: remove one first.";
    if (p.sounds.length > 100) return "A video can have up to 100 pieces of music and sound: remove one first.";
    if (p.clips.reduce((n, c) => n + lenOf(c), 0) > 600.5) return "A video can be up to 10 minutes long: remove or shorten a clip first.";
    return "";
  }
  function change(fn, panelToo = true) {
    const was = JSON.stringify(V.project);
    fn(V.project);
    follow(JSON.parse(was));   // (8.37, item 50: titles stay with the clip under them)
    const why = overLimit(V.project);
    if (why) { V.project = JSON.parse(was); toast(why, true); changed(panelToo); return false; }
    V.undo.push(was);
    if (V.undo.length > Studio.UNDO) V.undo.shift();
    V.redo = [];
    changed(panelToo);
    return true;
  }
  function histStep(from, to) {
    if (!from.length || !V.project || V.drag) return;   // (8.37: not in the middle of a drag, which keeps its own step)
    pause();
    to.push(JSON.stringify(V.project));
    V.project = JSON.parse(from.pop());
    V.typing = false;
    changed(true);
  }
  const undo = () => histStep(V.undo, V.redo);
  const redo = () => histStep(V.redo, V.undo);

  // ---------------------------------------------------------------- drawing it all
  function renderAll() {
    if (!V.el || !V.project) return;
    drawTop(); panel(); drawTl(); syncMedia(true); draw();
  }
  function drawTop() {
    if (!V.project) return;
    $v("#veNameBtn").textContent = P().name || "Untitled video";
    setState(V.dirty ? "changed" : V.state || "saved");
    $v("#veUndo").disabled = !V.undo.length;
    $v("#veRedo").disabled = !V.redo.length;
    const empty = !P().clips.length, e = $v("#veEmpty");
    e.hidden = !empty;
    $v("#veMake").disabled = empty;   // (Phase 5 layout check: nothing to make until a clip is in)
    // (8.35) nor anything to split, copy or take out while the video has nothing in it at all
    const nothing = empty && !P().titles.length && !P().sounds.length;
    for (const id of ["#veSplit", "#veDup", "#veRemove"]) $v(id).disabled = nothing;
    if (empty) e.innerHTML = `<p><b>Nothing in this video yet</b></p><p class="hint">Use Add to put in saved scenes, music videos, your own video files, pictures and titles, or Add to my video in Scene's Save picture or video.</p><button type="button" class="btn small primary" data-act="add">Add…</button>`;
  }
  function previewFrame(c) {
    if (c.kind === "pic") {
      let img = M.imgs.get(c.m);
      if (!img) { img = new Image(); img.decoding = "async"; img.onload = () => { if (!V.playing) draw(); }; img.src = mediaUrl(V.id, c.m); M.imgs.set(c.m, img); }
      return img.complete && img.naturalWidth ? img : null;
    }
    if (c.kind === "card") return null;
    const el = vidFor(c);
    return el.readyState >= 2 ? el : null;
  }
  function draw() {
    const cv = $v("#veCv");
    if (!cv || !V.project) return;
    // (plan 264: standing at the very start, the fade in from black would show nothing at all: the picture instead)
    drawAt(cv.getContext("2d"), cv.width, cv.height, V.t < 0.01 && !V.playing && P().start !== "cut" ? {...P(), start: "cut"} : P(), V.t, previewFrame);
    $v("#veTime").textContent = `${tm(V.t, true)} of ${tm(layout(P()).total, true)}`;   // (8.37: both in tenths, so the end reads as the end)
  }

  // ---------------------------------------------------------------- the preview's players
  function vidFor(c) {
    let v = M.vids.get(c.id);
    if (v && v.m !== c.m) { dropVid(c.id); v = null; }
    if (!v) {
      const el = document.createElement("video");
      el.preload = "auto"; el.playsInline = true; el.muted = true;
      el.addEventListener("seeked", () => { if (!V.playing) draw(); });
      el.addEventListener("loadeddata", () => { if (!V.playing) { syncMedia(true); draw(); } });
      el.src = mediaUrl(V.id, c.m);
      $v("#veMedia").appendChild(el);
      v = {el, m: c.m, seekAt: 0};
      M.vids.set(c.id, v);
    }
    v.used = performance.now();
    if (M.vids.size > 8) {   // (a few kept ready; the rest let go)
      const old = [...M.vids.entries()].filter(([, x]) => x !== v && x.el.paused).sort((a, b) => a[1].used - b[1].used);
      for (const [id] of old.slice(0, M.vids.size - 8)) dropVid(id);
    }
    return v.el;
  }
  function dropVid(id) {
    const v = M.vids.get(id);
    if (!v) return;
    v.el.pause(); v.el.removeAttribute("src"); v.el.load(); v.el.remove();
    M.vids.delete(id);
  }
  function dropMedia() {
    for (const id of [...M.vids.keys()]) dropVid(id);
    for (const a of M.auds.values()) { a.el.pause(); a.el.removeAttribute("src"); a.el.load(); a.el.remove(); }
    M.auds.clear(); M.imgs.clear();
  }
  // every player where it should be at V.t: playing (and as loud as it should be) while the video plays, else still
  function syncMedia(force) {
    if (!V.project || !V.el) return;
    const p = P(), L = layout(p), t = V.t, now = performance.now(), live = new Set();
    for (const [x, c] of L.clips.flatMap(y => y.c.pair ? [[y, y.c], [y, y.c.pair]] : [[y, y.c]])) {   // (8.45: and the one shown with it)
      if (!moving(c)) continue;
      const soon = t >= x.start - 1 && t < x.end;
      if (!soon) continue;
      const v = (vidFor(c), M.vids.get(c.id)), el = v.el, lt = mediaAt(x, t, c);
      live.add(c.id);
      if (V.playing && t >= x.start && lt < c.out - 1e-3) {
        const g = c === x.c ? clipGain(p, x.i, t, L) : pairGain(p, x.i, t, L);
        if (el.playbackRate !== rateOf(c)) { el.preservesPitch = false; el.playbackRate = rateOf(c); }   // (its sound slower and deeper, as the finished video has it)
        el.muted = g <= 0; el.volume = clamp01(g);
        if (Math.abs(el.currentTime - lt) > 0.3 && now - v.seekAt > 900) { el.currentTime = lt; v.seekAt = now; }
        if (el.paused) el.play().catch(() => {});
      } else {
        if (!el.paused) el.pause();
        if ((force || !V.playing) && Math.abs(el.currentTime - lt) > 0.02 && el.readyState >= 1) el.currentTime = lt;
      }
    }
    for (const [id, v] of M.vids) if (!live.has(id) && !v.el.paused) v.el.pause();
    const liveS = new Set();
    for (const s of p.sounds) {
      if (t < s.at - 1 || t >= s.at + s.dur) continue;
      let a = M.auds.get(s.id);
      if (a && a.src !== s.src) { a.el.pause(); a.el.remove(); M.auds.delete(s.id); a = null; }
      if (!a) { const el = new Audio(); el.preload = "auto"; el.src = soundSrcUrl(s.src); $v("#veMedia").appendChild(el); a = {el, src: s.src, seekAt: 0}; M.auds.set(s.id, a); }
      liveS.add(s.id);
      const lt = s.in + Math.max(0, t - s.at);
      if (V.playing && t >= s.at) {
        a.el.volume = clamp01(soundGain(p, s, t, L.total));
        if (Math.abs(a.el.currentTime - lt) > 0.3 && now - a.seekAt > 900) { a.el.currentTime = lt; a.seekAt = now; }
        if (a.el.paused) a.el.play().catch(() => {});
      } else {
        if (!a.el.paused) a.el.pause();
        if (a.el.readyState >= 1 && Math.abs(a.el.currentTime - lt) > 0.05) a.el.currentTime = lt;
      }
    }
    for (const [id, a] of M.auds) if (!liveS.has(id) && !a.el.paused) a.el.pause();
  }
  function play() {
    if (V.playing) return pause();
    const total = layout(P()).total;
    if (!total) return toast("Add a clip first.");
    if (V.t >= total - 0.02) V.t = 0;
    V.playing = true; V.t0 = performance.now() - V.t * 1000;
    $v("#vePlay").textContent = "Pause";
    syncMedia(true);
    tick();
  }
  function pause() {
    if (!V.playing) return;
    V.playing = false;
    cancelAnimationFrame(V.raf);
    if (V.el) $v("#vePlay").textContent = "Play";
    syncMedia(true); draw();
  }
  function tick() {
    if (!V.playing || !V.open) return;
    const total = layout(P()).total;
    V.t = (performance.now() - V.t0) / 1000;
    if (V.t >= total) { V.t = total; pause(); placeHead(true); return; }
    syncMedia(false); draw(); placeHead(true);
    V.raf = requestAnimationFrame(tick);
  }
  function seek(t) {
    V.t = clamp(t, 0, layout(P()).total);
    if (V.playing) V.t0 = performance.now() - V.t * 1000;
    syncMedia(true); draw(); placeHead(false);
  }

  // ---------------------------------------------------------------- the panel
  const fld = (label, control, cls = "") => `<label class="sc-field${cls}"><span>${label}</span>${control}</label>`;
  const opts = (names, cur) => Object.entries(names).map(([k, t]) => `<option value="${k}"${k === cur ? " selected" : ""}>${esc2(t)}</option>`).join("");
  function joinOpts(j, withCut = true) {
    const list = withCut ? [[`cut:${j?.k === "cut" ? j.d : 0.5}`, "Cut"]] : [];
    for (const k of ["xfade", "black", "white", "slide"]) for (const d of [0.25, 0.5, 1]) list.push([`${k}:${d}`, `${JOIN_NAME[k]}, ${LEN_NAME[d]}`]);
    const cur = j ? `${j.k}:${j.d}` : "xfade:0.5";
    if (!list.some(([v]) => v === cur)) list.push([cur, joinText(j)]);
    return list.map(([v, t]) => `<option value="${v}"${v === cur ? " selected" : ""}>${esc2(t)}</option>`).join("");
  }
  function panel() {
    const box = $v("#vePanel");
    if (!box || !V.project) return;
    if (manyPanel()) return;
    const p = P(), it = selItem(), L = layout(p);
    if (!it) {
      box.innerHTML = `<h3 class="ve-ph">The video</h3><p class="ve-sub">${p.clips.length === 1 ? "1 clip" : `${p.clips.length} clips`} · ${tm(L.total)} · ${p.size}p</p>`
        + fld("Start", `<select data-f="v.start">${opts({fade: "Fade in from black", cut: "Straight in"}, p.start)}</select>`)
        + fld("End", `<select data-f="v.end">${opts({fade: "Fade out to black", cut: "Stop straight away"}, p.end)}</select>`)
        + fld("New joins", `<select data-f="v.join">${joinOpts(p.join)}</select>`)
        + fld("Size", `<select data-f="v.size">${opts({720: "720p, a smaller file", 1080: "1080p, sharper"}, p.size)}</select>`)
        + `<p class="hint">Click a clip, a title or a sound to change it, or a square between clips to change how they join.</p>`;
      return;
    }
    if (V.sel.k === "clip") {
      const c = it, x = L.clips.find(y => y.c === c), first = x?.i === 0, isMoving = moving(c);
      let h = `<h3 class="ve-ph">${esc2(c.name || KIND_NAME[c.kind])}</h3><p class="ve-sub">${KIND_NAME[c.kind]} · ${isMoving ? `${secs(lenOf(c))}${rateOf(c) === 1 ? ` of ${secs(c.len)}` : ""}` : secs(lenOf(c))}</p>`;
      h += fld("Name", `<input type="text" data-f="c.name" maxlength="120" value="${esc2(c.name)}">`);
      if (c.kind === "card") {
        h += fld("Words", `<input type="text" data-f="c.text" maxlength="120" value="${esc2(c.text)}">`)
          + fld("Second line (optional)", `<input type="text" data-f="c.text2" maxlength="120" value="${esc2(c.text2)}">`)
          + `<div class="ve-two">${fld("Lettering", `<select data-f="c.font">${opts(FONT_NAME, c.font)}</select>`)}${inkField("c.colour", c.colour)}</div>${window.StudioColour?.swatches("veInk") || ""}`
          + fld("Background", `<select data-f="c.bg">${opts(BG_NAME, c.bg)}</select>`);
      }
      if (isMoving) {
        const th = thumbUrl(c.m);
        h += speedField(c) + `<div class="sc-field"><span id="veTrimL">Part used</span><div class="ve-trim" style="${th ? `background-image:url(${th})` : ""}">`
          + `<i class="ve-trim-off l" style="width:${(c.in / c.len) * 100}%"></i><i class="ve-trim-off r" style="width:${(1 - c.out / c.len) * 100}%"></i>`
          + `<input type="range" data-f="c.in" min="0" max="${c.len}" step="0.05" value="${c.in}" aria-label="Where the part used starts" title="Drag to start later">`
          + `<input type="range" data-f="c.out" min="0" max="${c.len}" step="0.05" value="${c.out}" aria-label="Where the part used ends" title="Drag to end sooner"></div>`
          + `<div class="ve-two"><label class="ve-num">Starts <input type="number" data-f="c.inN" min="0" max="${c.len}" step="0.1" value="${+c.in.toFixed(2)}"> s</label>`
          + `<label class="ve-num">Ends <input type="number" data-f="c.outN" min="0" max="${c.len}" step="0.1" value="${+c.out.toFixed(2)}"> s</label></div></div>`;
      } else h += fld("Length", `<span class="ve-num"><input type="number" data-f="c.length" min="0.5" max="60" step="0.5" value="${+lenOf(c).toFixed(2)}"> seconds</span>`);
      h += fld("Camera", `<select data-f="c.cam">${opts(CAM_NAME, c.cam)}</select>`);
      if (!first) h += fld("Into this clip", `<select data-f="c.join">${joinOpts(c.join)}</select>`);
      if (isMoving) h += c.sound ? (c.vary?.length ? volumeField(c, "c") : fld("Its own sound", `<input type="range" data-f="c.vol" min="0" max="100" step="1" value="${Math.round((c.vol ?? 1) * 100)}" aria-label="How loud its own sound is">`)) + varyBtn(c)
        : `<p class="hint">This clip has no sound of its own.</p>`;
      h += pairField(c, x);
      h += `<div class="sc-tools ve-acts">${c.kind === "scene" ? `<button type="button" class="btn small" data-act="inscene" title="Open this clip's own copy of the scene">Change it in Scene</button>` : ""}<button type="button" class="btn small" data-act="remove">Remove</button></div>`;
      if (c.kind === "scene") h += `<p class="hint">Opens this clip's own copy of the scene; Add to my video brings it back here.</p>`;
      box.innerHTML = h;
      if (isMoving && !V.thumbs.has(c.m)) thumb(c).then(() => { if (selItem() === c) { const tr = box.querySelector(".ve-trim"), th = thumbUrl(c.m); if (tr && th) tr.style.backgroundImage = `url(${th})`; } });
      return;
    }
    if (V.sel.k === "title") {
      const ti = it;
      box.innerHTML = `<h3 class="ve-ph">Title</h3><p class="ve-sub">From ${tm(ti.at, true)} for ${secs(ti.dur)}</p>`
        + fld("Words", `<input type="text" data-f="t.text" maxlength="120" value="${esc2(ti.text)}">`)
        + fld("Second line (optional)", `<input type="text" data-f="t.text2" maxlength="120" value="${esc2(ti.text2)}">`)
        + fld("Style", `<select data-f="t.style">${opts(STYLE_NAME, ti.style)}</select>`)
        + `<div class="ve-two">${fld("Lettering", `<select data-f="t.font">${opts(FONT_NAME, ti.font)}</select>`)}${inkField("t.colour", ti.colour)}</div>${window.StudioColour?.swatches("veInk") || ""}`
        + fld("Comes and goes", `<select data-f="t.fade">${opts({1: "Fades in and out", 0: "Straight away"}, ti.fade === false ? "0" : "1")}</select>`)
        + `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="remove">Remove</button></div>`
        + `<p class="hint">${ti.style === "roll" ? "Commas in the second line start new lines. " : ""}Drag it along the Titles row to move it, or its ends to change how long it shows.</p>`;
      return;
    }
    const s = it;
    box.innerHTML = `<h3 class="ve-ph">${esc2(s.name || "Sound")}</h3><p class="ve-sub">${s.src.startsWith("own:") ? "Your own" : s.src.startsWith("radio:") ? "On the game's radio" : "The game's"} · ${secs(s.dur)} from ${tm(s.at, true)}</p>`
      + (s.vary?.length ? volumeField(s, "s") : fld("Volume", `<input type="range" data-f="s.vol" min="0" max="100" step="1" value="${Math.round((s.vol ?? 0.8) * 100)}" aria-label="How loud it is">`)) + varyBtn(s)
      + `<label class="sc-check"><input type="checkbox" data-f="s.fade"${s.fade !== false ? " checked" : ""}> Fades in and out</label>`
      + beatField(s) + fld("Row", `<select data-f="s.row">${opts({music: "Music", sounds: "Sounds"}, s.row)}</select>`)
      + `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="remove">Remove</button></div>`
      + `<p class="hint">Drag it along its row to move it, or its ends to use less of it.</p>`;
  }
  // (8.37, item 48) the titles' colour: Make for the game's colour picker, with a colour code and the last colours used
  const inkOf = c => INK[c] || (/^#[0-9a-f]{6}$/.test(c || "") ? c : INK.white);
  const inkField = (f, c) => window.StudioColour ? window.StudioColour.field("veInk", inkOf(c), "Colour", "", `data-f="${f}"`)
    : fld("Colour", `<select data-f="${f}">${opts(COLOUR_NAME, c)}</select>`);
  const dark = c => { const n = parseInt(c.slice(1), 16); return 0.299 * (n >> 16) + 0.587 * (n >> 8 & 255) + 0.114 * (n & 255) < 60; };
  function onField(e, done) {
    const el = e.target, f = el.dataset?.f;
    if (!f || !V.project) return;
    const live = el.type === "text" || el.type === "range" || el.type === "color";
    const v = el.type === "checkbox" ? el.checked : el.type === "range" || el.type === "number" ? +el.value : el.value;
    if (live) {
      if (done) { V.typing = false; return; }
      if (!V.typing) { before(); V.typing = true; }
      const was = JSON.stringify(V.project);
      apply(f, v, el);
      follow(JSON.parse(was));
      const why = overLimit(V.project);
      if (why) { V.project = JSON.parse(was); toast(why, true); panel(); return; }
      changed(false);
      if (f === "c.in" || f === "c.out") trimShow(f);
      return;
    }
    if (!done) return;
    if (el.type === "number" && !Number.isFinite(v)) { panel(); return; }
    const was = JSON.stringify(V.project);
    apply(f, v, el);
    follow(JSON.parse(was));
    const why = overLimit(V.project);
    if (why) { V.project = JSON.parse(was); toast(why, true); changed(true, f); return; }
    V.undo.push(was); if (V.undo.length > Studio.UNDO) V.undo.shift(); V.redo = [];
    changed(true, f);
  }
  function apply(f, v, el) {
    const p = P(), it = selItem(), [w, key] = f.split(".");
    const jn = s => { const [k, d] = String(s).split(":"); return {k, d: clamp(+d || 0.5, 0.1, 2)}; };
    if (w === "v") {
      if (key === "join") p.join = jn(v); else p[key] = String(v);
      return;
    }
    if (!it) return;
    if (w === "c") {
      const c = it;
      if (effectApply(c, key, v)) return;
      if (key === "join") c.join = jn(v);
      else if (key === "vol") c.vol = clamp01(v / 100);
      else if (key === "in" || key === "inN") { c.in = r3(clamp(v, 0, c.out - 0.1)); if (el && key === "in" && +el.value !== c.in) el.value = c.in; }
      else if (key === "out" || key === "outN") { c.out = r3(clamp(v, c.in + 0.1, c.len)); if (el && key === "out" && +el.value !== c.out) el.value = c.out; }
      else if (key === "length") { c.in = 0; c.out = r3(clamp(v, 0.5, Math.min(60, c.len))); }
      else if (key === "cam") { c.cam = String(v); delete c.camFrom; delete c.camTo; }   // (a new move runs over the whole clip)
      else c[key] = String(v);
      return;
    }
    if (w === "t") { if (key === "fade") it.fade = v === "1"; else it[key] = String(v); return; }
    if (effectApply(it, key, v)) return;
    if (key === "vol") it.vol = clamp01(v / 100);
    else if (key === "fade") it.fade = !!v;
    else it[key] = String(v);
  }
  // while a trim handle moves: the dimmed parts follow, and the picture shows the frame at that end
  function trimShow(f) {
    const c = selItem(), x = layout(P()).clips.find(y => y.c === c);
    const tr = $v("#vePanel .ve-trim");
    if (!c || !x || !tr) return;
    tr.querySelector(".l").style.width = `${(c.in / c.len) * 100}%`;
    tr.querySelector(".r").style.width = `${(1 - c.out / c.len) * 100}%`;
    const nIn = $v('#vePanel [data-f="c.inN"]'), nOut = $v('#vePanel [data-f="c.outN"]');
    if (nIn) nIn.value = +c.in.toFixed(2);
    if (nOut) nOut.value = +c.out.toFixed(2);
    seek(f === "c.in" ? x.start : Math.max(x.start, x.end - 0.02));
  }

  // ---------------------------------------------------------------- the timeline
  const X = t => LABEL + t * V.pps;
  const tAtX = (clientX, el) => (clientX - el.getBoundingClientRect().left - LABEL) / V.pps;
  function drawTl() {
    if (!V.el || !V.project) return;
    const p = P(), L = layout(p), pps = V.pps;
    const far = Math.max(L.total, ...p.titles.map(ti => ti.at + ti.dur), ...p.sounds.map(s => s.at + s.dur), 0);
    const width = Math.max($v("#veScroll").clientWidth, X(far + 8));
    $v("#veTracks").style.width = width + "px";
    // the ruler: a mark every 1, 2, 5, 10 or more seconds, at least 64 px apart
    const step = [0.5, 1, 2, 5, 10, 15, 30, 60, 120].find(s => s * pps >= 64) || 300;
    let marks = "";
    for (let s = 0; X(s) < width; s += step) marks += `<span style="left:${X(s)}px"${s ? "" : ` class="ve-r0"`}>${tm(s)}</span>`;
    $v("#veRuler").innerHTML = `<span class="ve-lab" aria-hidden="true"></span>${marks}`;
    const on = isOn;
    const edgeHtml = `<span class="ve-edge l" data-edge="l" aria-hidden="true"></span><span class="ve-edge r" data-edge="r" aria-hidden="true"></span>`;
    const edgesFor = w => w * pps >= SHORT_PX ? edgeHtml : "";   // (8.37, item 50: a very short one is all handle, so it couldn't be moved)
    const titles = p.titles.map(ti => `<div class="ve-bar ve-title${on("title", ti.id)}" data-ve="title:${ti.id}" tabindex="0" role="button" aria-label="Title, ${esc2(ti.text || "no words")}, from ${tm(ti.at, true)}" style="left:${X(ti.at)}px;width:${Math.max(8, ti.dur * pps)}px">${edgesFor(ti.dur)}<span class="ve-bt">${esc2(ti.text || "Title")}</span></div>`).join("");
    const clips = L.clips.map(x => {
      const c = x.c, th = thumbUrl(c.m);
      const bg = c.kind === "pic" ? `background-image:url(${mediaUrl(V.id, c.m)})` : th ? `background-image:url(${th})` : c.kind === "card" ? `background-color:${CARD_BG[c.bg] || "#000"};color:${inkOf(c.colour)}` : "";
      if (moving(c) && !V.thumbs.has(c.m)) thumb(c).then(() => drawTl());
      return `<div class="ve-clip k-${c.kind}${on("clip", c.id)}" data-ve="clip:${c.id}" tabindex="0" role="button" aria-label="${KIND_NAME[c.kind]}, ${esc2(c.name || c.text || "")}, ${secs(x.len)}" style="left:${X(x.start)}px;width:${Math.max(10, x.len * pps)}px;z-index:${x.i + 1};${bg}">`
        + edgesFor(x.len) + (c.kind === "card" ? `<span class="ve-ct">${esc2(c.text || "Title card")}</span>` : "")
        + (c.cam && c.cam !== "none" ? `<span class="ve-km">${CAM_NAME[c.cam]}</span>` : "")
        + `<span class="ve-nm"><b>${esc2(c.name || KIND_NAME[c.kind])}</b> · ${secs(x.len)}</span></div>`;
    }).join("");
    // (8.37) the end of a clip that cross-fades or slides into the next is under that clip: its handle drawn over both
    const over = L.clips.filter(x => x.outO * pps >= 7).map(x => `<span class="ve-edge r ve-over${on("clip", x.c.id)}" data-ve="clip:${x.c.id}" data-edge="r" aria-hidden="true" style="left:${X(x.end) - 7}px"></span>`).join("");
    const joins = L.clips.slice(1).map(x => `<button type="button" class="ve-join${x.c.join?.k === "cut" ? " cut" : ""}${V.pop?.i === x.i ? " on" : ""}" data-ve="join:${x.i}" style="left:${X(x.start + x.inO / 2)}px" title="${esc2(joinText(x.c.join))}" aria-label="How ${esc2(L.clips[x.i - 1].c.name || "the clip before")} and ${esc2(x.c.name || "the next clip")} join: ${esc2(joinText(x.c.join))}"></button>`).join("");
    const sound = row => p.sounds.filter(s => s.row === row).map(s => `<div class="ve-bar ve-${row}${on("sound", s.id)}" data-ve="sound:${s.id}" tabindex="0" role="button" aria-label="${row === "music" ? "Music" : "Sound"}, ${esc2(s.name)}, from ${tm(s.at, true)}" style="left:${X(s.at)}px;width:${Math.max(8, s.dur * pps)}px">${edgesFor(s.dur)}`
      + (s.fade !== false ? `<span class="ve-fl" style="width:${Math.min(1, s.dur / 2) * pps}px"></span><span class="ve-fr" style="width:${Math.min(1, s.dur / 2) * pps}px"></span>` : "") + (row === "music" ? beatMarks(s) : "") + `<span class="ve-bt">${esc2(s.name || "Sound")}</span></div>`).join("");
    const a = document.activeElement, f = V.el.contains(a) ? a.closest?.("#veRows [data-ve]")?.dataset.ve : "";
    $v("#veRows").innerHTML = `<div class="ve-trk"><span class="ve-lab">Titles</span>${titles}</div>`
      + `<div class="ve-trk ve-pic"><span class="ve-lab">Picture</span>${clips}${over}${joins}${p.clips.length ? "" : `<span class="ve-none">Clips go here</span>`}</div>`
      + `<div class="ve-trk"><span class="ve-lab">Music</span>${sound("music")}</div>`
      + `<div class="ve-trk"><span class="ve-lab">Sounds</span>${sound("sounds")}</div>`;
    V.refocus = true;   // (8.45: the focus put back isn't the player choosing that clip again)
    if (f) ($v(`#veRows [data-ve="${f}"]`) || V.el.querySelector("#veScroll") || V.el)?.focus({preventScroll: true});   // (gone: the timeline keeps the keys, not Scene)
    V.refocus = false;
    placeHead(false);
  }
  function placeHead(follow, keepT) {
    const h = $v("#veHead");
    if (!h) return;
    splitSay();
    h.style.left = X(V.t) + "px";
    const sc = $v("#veScroll"), x = X(keepT ?? V.t);
    if (keepT != null) sc.scrollLeft = Math.max(0, x - sc.clientWidth / 2);
    else if (follow && (x > sc.scrollLeft + sc.clientWidth - 40 || x < sc.scrollLeft + LABEL)) sc.scrollLeft = Math.max(0, x - LABEL - 20);
  }
  function select(k, id, scroll = true) {
    V.sel = k ? {k, id} : null;
    V.many = null;
    V.typing = false;
    closePop();
    drawTl(); panel();
    if (scroll && k) $v(`#veRows [data-ve="${k}:${id}"]`)?.scrollIntoView?.({block: "nearest", inline: "nearest"});
  }
  // pointer on the timeline: the red line, a clip moved or trimmed, a title or a sound moved or lengthened
  function tlDown(e) {
    if (e.button !== 0 || !V.project) return;
    const area = e.currentTarget, t = e.target, it = t.closest("[data-ve]");
    if (it?.dataset.ve.startsWith("join:")) { e.preventDefault(); return openPop(+it.dataset.ve.slice(5), it); }
    if (t.closest(".ve-lab")) return;
    if (!it) {
      V.drag = {kind: "head", area};
      try { area.setPointerCapture(e.pointerId); } catch {}
      if (V.sel && area.id === "veRows" && !e.shiftKey) select(null);
      seek(tAtX(e.clientX, area));
      return;
    }
    const [k, id] = it.dataset.ve.split(":");
    if (!e.shiftKey && V.many?.size > 1 && V.many.has(`${k}:${id}`) && !t.closest(".ve-edge")) { e.preventDefault(); it.focus({preventScroll: true}); return manyDragStart(e, it, area); }   // (8.45)
    if (e.shiftKey) { e.preventDefault(); manyToggle(k, id); $v(`#veRows [data-ve="${k}:${id}"]`)?.focus({preventScroll: true}); return; }   // (8.37, item 50: several at once)
    if (V.sel?.k !== k || V.sel.id !== id || V.many) select(k, id, false);
    const item = selItem();
    if (!item) return;
    e.preventDefault();
    const cur = area.querySelector(`[data-ve="${k}:${id}"]`) || it;
    cur.focus({preventScroll: true});
    const snap = JSON.stringify(P());
    V.drag = {kind: k, id, edge: t.closest(".ve-edge")?.dataset.edge || "", x0: e.clientX, snap, was: JSON.parse(snap), orig: {...item}, moved: false, area, el: cur};
    try { area.setPointerCapture(e.pointerId); } catch {}
  }
  function tlMove(e) {
    const d = V.drag;
    if (!d) return;
    if (d.kind === "head") return seek(tAtX(e.clientX, d.area));
    const dx = e.clientX - d.x0;
    if (!d.moved && Math.abs(dx) < 4) return;
    d.moved = true;
    if (d.kind === "many") return manyDragMove(e, d);
    const dt = dx / V.pps, o = d.orig, it = selItem();
    if (!it) return;
    if (d.kind === "clip" && !d.edge) {   // (reordered: the clip follows the pointer; a mark shows where it goes)
      if (!d.el.isConnected) d.el = d.area.querySelector(`[data-ve="clip:${d.id}"]`) || d.el;   // (8.37: the timeline was drawn again meanwhile)
      d.el.style.transform = `translateX(${dx}px)`; d.el.classList.add("lift");
      const L = layout(P()), others = L.clips.filter(x => x.c.id !== d.id), tp = tAtX(e.clientX, d.area);
      d.to = others.filter(x => x.start + x.len / 2 < tp).length;
      const at = d.to < others.length ? others[d.to].start : others.length ? others.at(-1).end : 0;
      let mark = $v("#veDrop");
      if (!mark) { mark = document.createElement("i"); mark.id = "veDrop"; mark.className = "ve-drop"; $v("#veRows .ve-pic").appendChild(mark); }
      mark.style.left = X(at) + "px";
      return;
    }
    if (d.kind === "clip") {
      const c = it, isMoving = moving(c);
      if (isMoving) {
        if (d.edge === "l") c.in = r3(clamp(o.in + dt * rateOf(c), 0, c.out - 0.1 * Math.max(1, rateOf(c))));
        else c.out = r3(clamp(o.out + dt * rateOf(c), c.in + 0.1 * Math.max(1, rateOf(c)), c.len));
      } else { c.in = 0; c.out = r3(clamp(o.out + (d.edge === "l" ? -dt : dt), 0.5, Math.min(60, c.len))); }
    } else if (d.kind === "title") {
      if (!d.edge) it.at = r3(clamp(o.at + dt, 0, 600 - it.dur));
      else if (d.edge === "l") { const a = clamp(o.at + dt, 0, o.at + o.dur - 0.2); it.at = r3(a); it.dur = r3(o.at + o.dur - a); }
      else it.dur = r3(clamp(o.dur + dt, 0.2, 600 - it.at));
    } else {
      if (!d.edge) it.at = r3(clamp(o.at + dt, 0, 600));
      else if (d.edge === "l") { const m = clamp(dt, Math.max(-o.in, -o.at), o.dur - 0.1); it.at = r3(o.at + m); it.in = r3(o.in + m); it.dur = r3(o.dur - m); }
      else it.dur = r3(clamp(o.dur + dt, 0.1, it.len - it.in));
    }
    snapDrag(d, it, e);   // (8.37, item 50: onto the red line or an edge near it; Alt moves freely)
    if (d.kind === "clip") follow(d.was, true);   // (its titles with it)
    drawTl(); draw(); snapShow(d.snapAt);
    if (d.kind === "clip") { const x = layout(P()).clips.find(y => y.c.id === d.id); if (x) seek(d.edge === "l" ? x.start : Math.max(x.start, x.end - 0.02)); }
  }
  function tlUp(e) {
    const d = V.drag;
    if (!d) return;
    V.drag = null;
    try { d.area.releasePointerCapture(e.pointerId); } catch {}
    $v("#veDrop")?.remove(); snapShow(null);
    if (d.kind === "many" && !d.moved) { const [k, id] = d.el.dataset.ve.split(":"); return select(k, id, false); }   // (a click on one of several: that one)
    if (d.kind === "head" || !d.moved) return;
    if (d.kind === "clip" && !d.edge) {
      const cs = P().clips, from = cs.findIndex(c => c.id === d.id);
      if (from < 0 || d.to == null || d.to === from) { drawTl(); return; }
      const [c] = cs.splice(from, 1);
      cs.splice(d.to, 0, c);
      follow(d.was, true);
    }
    if (JSON.stringify(P()) === d.snap) { drawTl(); return; }
    const why = overLimit(P());
    if (why) { V.project = JSON.parse(d.snap); toast(why, true); changed(true); return; }   // (a picture dragged longer than the video can be)
    V.undo.push(d.snap);
    if (V.undo.length > Studio.UNDO) V.undo.shift();
    V.redo = [];
    changed(true);
  }
  // keys on a clip, title or sound in the timeline: Alt+arrows move it (a clip one place, the others a tenth of a second)
  function tlKey(e) {
    const it = e.target.closest?.("[data-ve]");
    if (!it || !e.altKey || !/^Arrow(Left|Right)$/.test(e.key)) return;
    e.preventDefault(); e.stopPropagation();
    const [k, id] = it.dataset.ve.split(":"), dir = e.key === "ArrowLeft" ? -1 : 1;
    if (V.many?.size > 1 && V.many.has(`${k}:${id}`)) { manyNudge(dir); $v(`#veRows [data-ve="${k}:${id}"]`)?.focus(); return; }
    if (k === "clip") {
      const cs = P().clips, i = cs.findIndex(c => c.id === id), j = i + dir;
      if (i < 0 || j < 0 || j >= cs.length) return;
      change(p => { const [c] = p.clips.splice(i, 1); p.clips.splice(j, 0, c); });
    } else if (k === "title" || k === "sound") {
      change(() => { const x = selItem(); if (x) x.at = r3(clamp(x.at + dir * 0.1, 0, 600 - (k === "title" ? x.dur : 0))); });
    }
    $v(`#veRows [data-ve="${k}:${id}"]`)?.focus();
  }
  // a frame from a clip's video for the timeline and the trim bar (one at a time, kept for the session)
  let thumbQ = Promise.resolve();
  function thumb(c) {
    if (V.thumbs.has(c.m)) return Promise.resolve();
    V.thumbs.set(c.m, "busy");
    const id = V.id, m = c.m, at = Math.min(c.in + 1, (c.in + c.out) / 2);
    thumbQ = thumbQ.then(() => new Promise(done => {
      const el = document.createElement("video");
      let to = 0;
      const end = url => { clearTimeout(to); el.removeAttribute("src"); el.load(); if (V.id === id) V.thumbs.set(m, url || "none"); done(); };
      to = setTimeout(() => end(""), 8000);
      el.muted = true; el.preload = "auto";
      el.onloadedmetadata = () => { el.currentTime = Math.min(at, Math.max(0, (el.duration || at) - 0.05)); };
      // (a frame drawn the moment the seek ends can still be black: drawn again a few times while it is)
      el.onseeked = async () => {
        try {
          const cv = document.createElement("canvas"), h = 72, w = Math.round(h * (el.videoWidth / el.videoHeight || 16 / 9));
          cv.width = w; cv.height = h;
          const g = cv.getContext("2d", {willReadFrequently: true});
          for (let tries = 0; tries < 4; tries++) {
            g.drawImage(el, 0, 0, w, h);
            const px = g.getImageData(0, 0, w, h).data;
            let lit = 0;
            for (let i = 0; i < px.length; i += 4 * 17) lit = Math.max(lit, px[i], px[i + 1], px[i + 2]);
            if (lit > 8) break;
            await new Promise(r => setTimeout(r, 150));
          }
          end(cv.toDataURL("image/jpeg", 0.75));
        } catch { end(""); }
      };
      el.onerror = () => end("");
      el.src = mediaUrl(id, m);
    }));
    return thumbQ;
  }

  // ---------------------------------------------------------------- clips: in, split, copied, out
  // where a new clip goes: before the clip under the red line if the line is in its first half, else after it
  // (plan 138) how much more fits, in seconds: each clip as long as it plays, so a slowed one counts for all of it
  const roomLeft = () => FILE_SECS - P().clips.reduce((n, c) => n + lenOf(c), 0);
  function insertIndex(t) {
    for (const x of layout(P()).clips) if (t < x.start + x.len / 2) return x.i;
    return P().clips.length;
  }
  // (end plan 1.4) `forVid`: the video the clips' files went into. Another video opened meanwhile doesn't get them.
  function addClips(list, forVid) {
    if (!list.length) return;
    if (forVid && forVid !== V.id) { toast("The video it was added to isn't open any more, so it wasn't added here."); return; }
    let i = insertIndex(V.t);
    change(p => { for (const c of list) p.clips.splice(i++, 0, c); });
    const x = layout(P()).clips.find(y => y.c === list[0]);
    if (x) V.t = x.start;
    select("clip", list.at(-1).id);
    syncMedia(true); draw(); placeHead(true);
  }
  function newClip(kind, more) {
    return {id: newId(), kind, m: "", name: "", len: 60, in: 0, out: 4, join: {...P().join}, cam: "none", vol: 1, sound: false, ...more};
  }
  function split() {
    const L = layout(P()), t = V.t;
    const at = L.clips.filter(x => t > x.start + 0.1 && t < x.end - 0.1);
    const x = at.find(y => V.sel?.k === "clip" && y.c.id === V.sel.id) || at.at(-1);
    if (!x) return toast("Put the red line inside a clip to split it.");
    const c = x.c, cut = r3(t - x.start), isMoving = moving(c);
    const b = {...JSON.parse(JSON.stringify(c)), id: newId(), join: {k: "cut", d: c.join?.d || 0.5}};
    change(p => {
      const a = p.clips[x.i];
      if (c.cam && c.cam !== "none") {   // (8.37: the camera move carries on across the cut, not starting again)
        const f0 = c.camFrom ?? 0, f1 = c.camTo ?? 1, mid = r3(f0 + (f1 - f0) * cut / lenOf(c));
        a.camTo = mid; b.camFrom = mid;
      }
      if (isMoving) { a.out = r3(c.in + cut * rateOf(c)); b.in = a.out; }
      else { b.in = 0; b.out = r3(lenOf(c) - cut); a.in = 0; a.out = cut; }
      if (b.pair) {   // (what's shown with it carries on too)
        const q = a.pair, at = r3(q.in + cut * rateOf(q));
        if (moving(q) && at >= q.out - 0.1) delete b.pair; else { b.pair.id = newId(); if (moving(q)) b.pair.in = at; }
      }
      p.clips.splice(x.i + 1, 0, b);
    });
    select("clip", b.id, false);
  }
  function duplicate() {
    const it = selItem();
    if (!it) return toast("Select a clip, a title or a sound first.");
    const copy = {...JSON.parse(JSON.stringify(it)), id: newId()};
    if (copy.pair) copy.pair.id = newId();
    if (V.sel.k === "clip") {
      change(p => { p.clips.splice(p.clips.indexOf(it) + 1, 0, copy); });
    } else if (V.sel.k === "title") {
      copy.at = r3(Math.min(600 - copy.dur, it.at + it.dur));
      change(p => { p.titles.push(copy); });
    } else {
      copy.at = r3(Math.min(600, it.at + it.dur));
      change(p => { p.sounds.push(copy); });
    }
    select(V.sel.k, copy.id);
  }
  function removeSel() {
    if (V.many?.size > 1) return removeMany();
    const it = selItem();
    if (!it) return toast("Select a clip, a title or a sound first.");
    const k = V.sel.k;
    change(p => {
      const arr = k === "clip" ? p.clips : k === "title" ? p.titles : p.sounds;
      arr.splice(arr.indexOf(it), 1);
    });
    if (k === "clip") dropVid(it.id);
    select(null);
  }
  async function changeInScene() {
    const c = selItem();
    if (!c || c.kind !== "scene") return;
    let got;
    try { got = await api(`/api/studio/edit/scene?id=${V.id}&m=${encodeURIComponent(c.m)}`); }
    catch (e) { return toast(couldntDo("open the clip's scene", e), true); }
    const id = V.id;
    await flush();
    hide();
    StudioVideos.replacing = {id, clip: c.id, name: c.name};
    let prev = null;
    try {
      if (!window.StudioScene?.state?.open) await window.StudioScene?.open?.({});
      const S = window.StudioScene.state;
      prev = S.scene && (S.scene.sims.length || S.scene.items.length) ? {doc: window.StudioScene.sceneDoc(), id: S.id} : null;   // (the scene open before, for Back)
      if (await window.StudioScene?.openDoc?.(got.scene) === false) throw new Error("Scene couldn't open it");
    } catch (e) { StudioVideos.replacing = null; return toast(couldntDo("open the clip's scene", e), true); }
    toast("Opened the clip's scene. When it's right, press Save picture or video, then A video, then Add to my video.", false, 0,
      prev ? {action: {label: "Back to the last one", run: () => { StudioVideos.replacing = null; window.StudioScene.openDoc(prev.doc, prev.id); }}} : undefined);
  }

  // ---------------------------------------------------------------- joins
  function openPop(i, btn) {
    const x = layout(P()).clips[i];
    if (!x) return;
    closeMenu();
    V.pop = {i, id: x.c.id};   // (8.37: the join kept by its clip, as splits, moves and Undo change the places)
    const prev = P().clips[i - 1], j = x.c.join || {k: "xfade", d: 0.5}, pop = $v("#veJoinPop");
    pop.innerHTML = `<h4 id="veJoinT">Between ${esc2(prev?.name || "the clip before")} and ${esc2(x.c.name || "this clip")}</h4>`
      + `<div class="ve-chips" role="group" aria-label="How they join">${Object.entries(JOIN_NAME).map(([k, t]) => `<button type="button" class="chip-btn${j.k === k ? " on" : ""}" data-act="jk:${k}" aria-pressed="${j.k === k}">${t}</button>`).join("")}</div>`
      + (j.k === "cut" ? "" : `<span class="ve-lbl">How long</span><div class="ve-chips" role="group" aria-label="How long">${[0.25, 0.5, 1].map(d => `<button type="button" class="chip-btn${j.d === d ? " on" : ""}" data-act="jd:${d}" aria-pressed="${j.d === d}">${LEN_NAME[d][0].toUpperCase() + LEN_NAME[d].slice(1)}</button>`).join("")}</div>`)
      + `<button type="button" class="btn link small" data-act="jall" title="Every join in this video, and new ones, the same">Use for every join</button>`;
    pop.hidden = false;
    const r = btn.getBoundingClientRect(), root = V.el.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
    pop.style.left = clamp(r.left + r.width / 2 - w / 2 - root.left, 8, root.width - w - 8) + "px";
    pop.style.top = Math.max(8, r.top - h - 10 - root.top) + "px";
    drawTl();
    (pop.querySelector(".chip-btn.on") || pop.querySelector(".chip-btn"))?.focus();
  }
  function closePop() {
    if (!V.pop) return;
    const i = V.pop.i;
    V.pop = null;
    const pop = $v("#veJoinPop");
    if (pop) pop.hidden = true;
    drawTl();
    $v(`#veRows [data-ve="join:${i}"]`)?.focus({preventScroll: true});
  }
  function joinAct(a) {
    const i = P().clips.findIndex(x => x.id === V.pop?.id), c = P().clips[i];
    if (i < 1) return closePop();
    const j = c.join || {k: "xfade", d: 0.5};
    if (a.startsWith("jk:")) change(() => { c.join = {k: a.slice(3), d: j.d}; });
    else if (a.startsWith("jd:")) change(() => { c.join = {k: j.k, d: +a.slice(3)}; });
    else if (a === "jall") { change(p => { p.join = {...j}; p.clips.forEach((x, n) => { if (n) x.join = {...j}; }); }); toast(`Every join is now: ${joinText(j).toLowerCase()}.`); }
    const btn = $v(`#veRows [data-ve="join:${i}"]`);
    if (btn) openPop(i, btn);
  }

  // ---------------------------------------------------------------- keys and buttons
  function onKey(e) {
    e.stopPropagation();   // (never Scene's)
    if (V.tour) { if (tourKey(e)) return; }
    const t = e.target, typing = t.closest?.("input:not([type=range]):not([type=checkbox]), textarea, select, [contenteditable=true]");
    if (e.key === "Escape") {
      e.preventDefault();
      if (!$v("#veDialog").hidden) return closeDlg();
      if (V.pop) return closePop();
      if (V.menu) { closeMenu(); return $v("#veFile").focus(); }
      if (V.sel || V.many) return select(null);   // (8.37, item 51: steps back first)
      return Studio.escClose(e, V.el.querySelector('[data-act="close"]'), "the video editor");
    }
    if (e.key === "Tab") return trap(e);
    if (!$v("#veDialog").hidden) return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && !e.altKey && (e.key === "z" || e.key === "Z" || e.key === "y" || e.key === "Y")) {
      if (typing && t.type === "text" && !V.typing) return;   // (the box's own undo while typing in it)
      e.preventDefault();
      return (e.key.toLowerCase() === "y" || e.shiftKey) ? redo() : undo();
    }
    if (typing || ctrl || e.altKey) return;
    const k = e.key;
    if (k === " " || k === "Spacebar") {   // (plays the video, except on a button or link outside the timeline, which Space presses)
      if (t.closest?.("a") || t.type === "checkbox" || (t.closest?.("button, [role=button], [role=tab], [role=menuitem]") && !t.closest("#veRows"))) return;
      e.preventDefault(); return play();
    }
    if (t.type === "range") return;
    if (k === "Home") { e.preventDefault(); return seek(0); }
    if (k === "End") { e.preventDefault(); return seek(layout(P()).total); }
    if (k === "ArrowLeft" || k === "ArrowRight") { e.preventDefault(); return seek(V.t + (k === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 1 : 1 / 30)); }
    if (k === "s" || k === "S") { e.preventDefault(); return split(); }
    if (k === "[" || k === "]") { e.preventDefault(); return trimAt(k === "["); }   // (8.37, item 50)
    if (k === "Delete" || k === "Backspace") { if (V.sel) { e.preventDefault(); removeSel(); } }
  }
  function trap(e) {
    const root = !$v("#veDialog").hidden ? $v("#veDialog") : V.pop ? $v("#veJoinPop") : V.tour ? $v("#veTour") : V.el;
    const all = [...root.querySelectorAll("button, select, input, a[href], [tabindex='0'], summary")].filter(x => !x.disabled && x.offsetParent !== null);
    if (!all.length) return;
    const i = all.indexOf(document.activeElement);
    if (e.shiftKey && i <= 0) { e.preventDefault(); all.at(-1).focus(); }
    else if (!e.shiftKey && (i === all.length - 1 || i < 0)) { e.preventDefault(); all[0].focus(); }
  }
  function onClick(e) {
    const b = e.target.closest("[data-act]");
    if (!b || b.disabled || !V.el.contains(b)) return;
    const a = b.dataset.act;
    if (a !== "file" && V.menu) closeMenu();
    if (/^(jk:|jd:|jall)/.test(a)) return joinAct(a);
    if (/^vary(go|off):/.test(a)) return varyAct(a);
    const go = {
      scene: toScene, close: () => close(), undo, redo, add: () => addDialog(), make: () => makeDialog(), help: () => tourStart(),
      file: () => (V.menu ? closeMenu() : openMenu()), new: () => fileNew(), openlist: () => openDialog(), rename: () => renameDialog(), delete: () => fileDelete(),
      home: () => seek(0), play, full: () => fullScreen(), split, dup: duplicate, remove: removeSel, inscene: () => changeInScene(),
      varyadd: varyAdd, beatfind: beatFind, beatcut: beatCut, pairon: pairOn, pairoff: pairOff, whole: wholeVideo, selnone: () => select(null), mvnew: () => musicVideoNew(),
    }[a];
    if (go && V.project) go();
  }
  // (8.37, item 30) a music video is made in Scene, from its Sims: the editor steps aside and the maker opens there
  async function musicVideoNew() {
    closeDlg();
    const here = !!document.querySelector("#studioScene");
    await close();
    if (!here && window.Studio?.scene) await window.Studio.scene({});
    const sc = window.StudioScene, S = sc?.state;
    if (!S?.open) return;
    for (let n = 0; n < 150 && S.actors.some(a => !a.sk && !a.err); n++) await new Promise(ok => setTimeout(ok, 100));   // (its Sims getting ready)
    if (S.actors.some(a => a.sk)) sc.musicVideo(); else sc.copyDialog();
  }
  async function toScene() {
    const here = !!document.querySelector("#studioScene");
    await close();
    if (!here && window.Studio?.scene) window.Studio.scene({});
  }
  function fullScreen() {
    if (document.fullscreenElement) return document.exitFullscreen().catch(() => {});
    $v("#veView").requestFullscreen?.().catch(() => toast("Couldn't show it on the whole screen: this window doesn't allow it.", true));
  }
  function openMenu() {
    V.menu = true;
    $v("#veFilePop").hidden = false; $v("#veFile").setAttribute("aria-expanded", "true");
    $v("#veFilePop .sc-mi")?.focus();
  }
  function closeMenu() {
    if (!V.el) return;
    V.menu = false;
    $v("#veFilePop").hidden = true; $v("#veFile").setAttribute("aria-expanded", "false");
  }

  // ---------------------------------------------------------------- boxes
  let dlgFrom = null;
  function dlg(title, body, wireFn, cls = "") {
    const box = $v("#veDialog");
    if (box.hidden) dlgFrom = document.activeElement;
    box.innerHTML = `<div class="sc-dlg ve-dlg${cls ? " " + cls : ""}" role="dialog" aria-modal="true" aria-labelledby="veDlgT"><div class="sc-dlg-head"><h3 id="veDlgT">${title}</h3>`
      + `<button type="button" class="x" data-ve-x aria-label="Close">×</button></div>${body}</div>`;
    box.hidden = false;
    box.querySelector("[data-ve-x]").onclick = () => closeDlg();
    box.onpointerdown = e => { if (e.target === box) closeDlg(); };
    wireFn?.(box.querySelector(".sc-dlg"));
    (box.querySelector("input:not([type=file]), select, .btn.primary") || box.querySelector("button"))?.focus();
  }
  function closeDlg() {
    const box = $v("#veDialog");
    if (!box || box.hidden) return;
    if (V.job && !V.job.done) return void toast("The video is still being made. Press Stop first.");   // (the box stays: Stop is in it; 522: said)
    box.hidden = true; box.innerHTML = "";
    const f = dlgFrom; dlgFrom = null;
    (f?.isConnected && f.offsetParent !== null ? f : V.el)?.focus({preventScroll: true});
  }
  function renameDialog() {
    dlg("Rename the video", fld("Name", `<input type="text" id="veRenameIn" maxlength="80" value="${esc2(P().name)}">`)
      + `<div class="sc-dlg-end"><button type="button" class="btn" data-ve-cancel>Cancel</button><button type="button" class="btn primary" id="veRenameGo">Rename</button></div>`, box => {
      const go = () => {
        const name = box.querySelector("#veRenameIn").value.replace(/[\x00-\x1f\x7f]/g, "").trim();
        if (!name) { box.querySelector("#veRenameIn").focus(); return toast("Give the video a name."); }
        if (name !== P().name) { change(p => { p.name = name; }); toast("Renamed"); }
        closeDlg();
      };
      box.querySelector("#veRenameGo").onclick = go;
      box.querySelector("[data-ve-cancel]").onclick = () => closeDlg();
      box.querySelector("#veRenameIn").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(); } };
      box.querySelector("#veRenameIn").select();
    });
  }
  async function fileNew() {
    if (!await flush()) return;
    try { await load(await newVideo()); toast("New video started"); }
    catch (e) { toast(couldntDo("start a new video", e), true); }
  }
  async function openDialog() {
    let vids;
    let gone = 0;
    try { const got = await api("/api/studio/edit/list"); vids = got.videos || []; gone = got.removed || 0; } catch (e) { return toast(couldntDo("list your videos", e), true); }
    const when = at => at ? dayMonth(at) : "";
    dlg("Open a video", (vids.length ? `<ul class="sc-list ve-vlist">${vids.map(v => `<li class="sc-row"><div><b>${esc2(v.name || "Untitled video")}</b><small>${v.clips === 1 ? "1 clip" : `${v.clips} clips`} · ${tm(v.dur)} · ${when(v.at)}${v.file ? " · made" : ""}</small></div>`
      + (v.id === V.id ? `<span class="hint">Open now</span>` : `<button type="button" class="btn small" data-ve-open="${v.id}">Open</button>`)
      + `<button type="button" class="btn small" data-ve-share="${v.id}" title="One file to send to a friend with the tracker">Share</button></li>`).join("")}</ul>` : `<p class="hint">No videos yet.</p>`)
      + `<div id="veGone"></div><div class="sc-dlg-end"><button type="button" class="btn" id="veOpenShared" title="A video, scene or photo Sim a friend shared">Open a shared file</button></div>`, box => {
      window.Studio?.removedVideos?.(box.querySelector("#veGone"), gone);
      box.onclick = async e => {
        const sh = e.target.closest("[data-ve-share]");   // (phase 4.3)
        if (sh) { if (sh.dataset.veShare !== V.id || await flush()) window.Studio?.share("video", [sh.dataset.veShare]); return; }
        if (e.target.closest("#veOpenShared")) return window.Studio?.openShared(() => openDialog());
        const b = e.target.closest("[data-ve-open]");
        if (!b) return;
        if (!await flush()) return;
        try { await load(b.dataset.veOpen); closeDlg(); } catch (err) { toast(couldntDo("open the video", err), true); }
      };
    });
  }
  async function fileDelete() {
    const id = V.id, name = P().name ? `“${P().name}”` : "the video";   // (8.35: named as the other Deleted messages)
    clearTimeout(V.saveT);
    if (V.dirty && !await flush()) return;
    try { await api("/api/studio/edit/delete", {id}); } catch (e) { return toast(couldntDo("delete the video", e), true); }
    store.set("veLast", "");
    try {
      const left = (await list()).filter(v => v.id !== id);
      await load(left[0]?.id || await newVideo());
    } catch (e) { toast(couldntDo("open another video", e), true); }
    const said = toast(`Deleted ${name}`, false, 0, {keep: true, action: {label: "Undo", run: async () => {
      try { await api("/api/studio/edit/restore", {id}); if (!await flush()) return; await load(id); toast("Put back"); }
      catch (e) { toast(couldntDo("put the video back", e), true); }
    }}});
    addEventListener("studio-removed-cleared", () => said.remove(), {once: true});   // (521) no Undo once the kept copy has gone
  }

  // ---------------------------------------------------------------- Add
  const ADD_TABS = [["scenes", "Saved scenes"], ["mv", "Music videos"], ["files", "Video files"], ["pics", "Pictures"], ["title", "A title"], ["timeline", "From the Timeline"], ["sound", "Music and sound"]];
  // (Phase 5, P3) title cards from the tracker's Timeline: a Sim's or a household's life events over a stretch of
  // time, oldest first, one card each ("Lilith grew up", "Lilith married Don"); a legacy gives one card per heir.
  // rows: the Timeline's changes (/api/hood/<h>/history), nameOf(guid): the Sim's first name.
  const TL_MAX = 60;
  const an = w => (/^[aeiou]/i.test(w) ? "an " : "a ") + w.toLowerCase();
  function timelineCards(rows, nameOf, from = 0, to = Infinity) {
    const out = [], seen = new Set();
    for (const c of [...rows].sort((a, b) => a.stamp - b.stamp)) {
      if (!(c.stamp >= from && c.stamp <= to)) continue;
      const who = nameOf(c.subject);
      if (!who) continue;
      let text = "", text2 = "";
      if (c.field === "new" && c.baby) text = `${who} was born`;
      else if (c.field === "age" && c.new) { text = `${who} grew up`; text2 = `Now ${an(c.new)}`; }
      else if (c.field === "partner" && c.new) {
        const m = /^(.*?)\s*(?:\(([^)]*)\))?$/.exec(String(c.new)), other = (m[1] || "").split(" ")[0], how = (m[2] || "married").toLowerCase();
        if (other) text = how === "married" ? `${who} married ${other}` : how === "engaged" ? `${who} got engaged to ${other}` : `${who} started going steady with ${other}`;
      }
      else if (c.field === "love" && c.new) text = `${who} fell in love with ${String(c.new).split(" ")[0]}`;
      else if (c.field === "dead" && c.new === "Yes") text = `${who} died`;
      else if (c.field === "level" && Number(c.new) > Number(c.old)) { text = `${who} was promoted`; text2 = `Level ${c.new}`; }
      else if (c.field === "goal" && c.new) { text = `${who} reached their goal`; text2 = String(c.new); }
      const key = c.subject + "|" + text;
      if (!text || seen.has(key + "|" + text2)) continue;
      seen.add(key + "|" + text2);
      out.push({text: text.slice(0, 120), text2: text2.slice(0, 120)});
    }
    return out;
  }
  // a legacy: one card per generation's heir (the founder first)
  function legacyCards() {   // (the tracker's own legacy layout: simsByGuid, legacyGens, isHeir, fullName are index.html's)
    const sims = simsByGuid(), founder = sims.get(data?.prefs?.legacy_founder);
    if (!founder) return [];
    return legacyGens(founder, sims).map((g, i) => [i, i === 0 ? founder : g.find(isHeir)]).filter(([, s]) => s)
      .map(([i, s]) => ({text: `Generation ${i + 1}: ${fullName(s)}`, text2: i === 0 ? "The founder" : "The heir"}));
  }
  function addDialog(tab = store.get("veAddTab", "scenes")) {
    if (!ADD_TABS.some(([k]) => k === tab)) tab = "scenes";
    dlg("Add to the video", `<div class="ve-add"><div class="ve-kinds" role="tablist" aria-label="What to add">${ADD_TABS.map(([k, t]) => `<button type="button" role="tab" class="ve-kind" data-ve-tab="${k}">${t}</button>`).join("")}`
      + `<p class="hint">To add a moment from Scene, use Add to my video in Scene's Save picture or video.</p></div><div class="ve-addbody" id="veAddBody" role="tabpanel"></div></div>`
      + `<p class="hint ve-addfoot">They go in at the red line; drag them anywhere afterwards.</p>`, box => {
      box.querySelector(".ve-kinds").onclick = e => { const b = e.target.closest("[data-ve-tab]"); if (b) addTab(box, b.dataset.veTab); };
      addTab(box, tab);
    }, "wide");
  }
  async function addTab(box, tab) {
    store.set("veAddTab", tab);
    box.querySelectorAll("[data-ve-tab]").forEach(b => { const on = b.dataset.veTab === tab; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
    const body = box.querySelector("#veAddBody");
    body.dataset.tab = tab;
    body.innerHTML = loadingHtml();
    const still = () => body.isConnected && body.dataset.tab === tab;
    const when = at => at ? dayMonth(at > 1e11 ? at / 1000 : at) : "";
    if (tab === "scenes") {
      let got;
      try { got = (await api("/api/studio/scenes")).scenes || []; } catch (e) { if (still()) body.innerHTML = `<p class="sc-err">${esc2(couldntDo("list your saved scenes", e))}</p>`; return; }
      if (!still()) return;
      got = got.filter(s => !s.error);
      body.innerHTML = got.length ? `<ul class="sc-list">${got.map(s => `<li class="sc-row"><div><b>${esc2(s.name)}</b><small>${esc2([s.who?.join(", "), when(s.saved)].filter(Boolean).join(" · "))}</small></div><button type="button" class="btn small" data-ve-scene="${s.id}">Add</button></li>`).join("")}</ul>`
        + `<p class="hint">Each is drawn as it plays on its own timeline, which takes a little while.</p>` : `<p class="hint">No saved scenes yet. Save one in Scene first.</p>`;
      body.onclick = e => { const b = e.target.closest("[data-ve-scene]"); if (b) fromScene(b.dataset.veScene); };
      return;
    }
    if (tab === "mv") {
      let got;
      try { got = (await api("/api/studio/mv/list")).videos || []; } catch (e) { if (still()) body.innerHTML = `<p class="sc-err">${esc2(couldntDo("list your music videos", e))}</p>`; return; }
      if (!still()) return;
      got = got.filter(v => v.file);
      body.innerHTML = got.length ? `<ul class="sc-list">${got.map(v => `<li class="sc-row"><div><b>${esc2(v.name || "Music video")}</b><small>${esc2(when(v.at))}</small></div><button type="button" class="btn small" data-ve-mv="${v.id}">Add</button></li>`).join("")}</ul>`
        : `<p class="hint">No music videos made yet. In Scene, press Dance from a video and choose the song's video under A whole song.</p>`;
      body.insertAdjacentHTML("afterbegin", `<div class="sc-tools"><button type="button" class="btn small" data-act="mvnew" title="Copy a song's dancers onto Sims in Scene">Make a music video…</button></div>`);   // (8.37, item 30)
      body.onclick = async e => {
        const b = e.target.closest("[data-ve-mv]");
        if (!b || b.disabled) return;
        b.disabled = true; b.textContent = "Adding…";
        try {
          const vid = V.id, r = await api("/api/studio/edit/mv", {id: vid, mv: b.dataset.veMv});
          const len = r3(await probe(mediaUrl(vid, r.m), "video"));
          closeDlg();
          addClips([newClip("mv", {m: r.m, name: String(r.name || "Music video").slice(0, 120), len, out: len, sound: true})], vid);
        } catch (err) { toast(couldntDo("add the music video", err), true); b.disabled = false; b.textContent = "Add"; }
      };
      return;
    }
    if (tab === "files") {   // (1.07) a video from the PC: a phone clip or any MP4 or MOV the page can read
      body.innerHTML = `<div class="sc-tools ve-pictools"><button type="button" class="btn small primary" id="veFileBtn">A video from this PC…</button><input type="file" id="veFileIn" accept="video/mp4, video/quicktime, .mp4, .m4v, .mov, .avi, .wmv, .mkv" hidden></div>`
        + `<p class="hint">MP4 or MOV, or another kind Windows can convert, up to ${FILE_MB} MB and ${FILE_SECS / 60} minutes. Phone videos work, held either way up.</p><div id="veFileSay" class="ve-filesay" aria-live="polite"></div>`;
      const say = h => { const el = body.querySelector("#veFileSay"); if (el) el.innerHTML = h; };
      body.onclick = e => { if (e.target.closest("#veFileBtn")) body.querySelector("#veFileIn").click(); };
      body.querySelector("#veFileIn").onchange = async e => {
        let f = e.target.files[0];
        const btn = body.querySelector("#veFileBtn");
        e.target.value = "";
        if (!f) return;
        const name = f.name.replace(/\.[^.]+$/, "").replace(/[\x00-\x1f\x7f]/g, "").slice(0, 120) || "Video";
        if (f.size > FILE_MB * 1e6) return say(`<p class="sc-err">Couldn't add ${esc2(name)}: it's ${Math.round(f.size / 1e6)} MB, more than ${FILE_MB} MB. Try a shorter video.</p>`);
        btn.disabled = true;
        try {
          say(loadingHtml(`Reading ${name}`));
          if (!window.StudioVideoMake) await window.StudioScene?.kit?.veLoad?.();   // (Scene loads it with the editor)
          const vm = window.StudioVideoMake;
          let inf = await vm.fileInfo(f);
          if (!inf.ok && window.StudioConvert?.could(f)) {   // (8.47)
            const g = await window.StudioConvert.offer(f, `${name} can't be added as it is: ${inf.why}.`);
            if (!g) return say(`<p class="hint">${esc2(name)} wasn't added.</p>`);   // (519: said once; the converter says what went wrong)
            f = g; inf = await vm.fileInfo(f);
          }
          if (!inf.ok) throw never(inf.why);
          if (inf.secs > FILE_SECS + 0.5) throw never(`it's ${tm(inf.secs)} long, more than ${FILE_SECS / 60} minutes`);
          const room = roomLeft();
          if (room < 0.5) throw never("the video is already 10 minutes long");
          // (plan 131, 138) Stop ends the copy; leaving.js knows one is under way
          say(`<div id="veFileProg"></div><div class="sc-tools"><button type="button" class="btn small" id="veFileStop">Stop</button></div>`);
          const job = V.copying = {off: false}, bar = share => { const el = body.querySelector("#veFileProg"); if (el) el.innerHTML = progHtml(share * 100, `Copying ${name} into the video`); };
          bar(0);
          body.querySelector("#veFileStop").onclick = x => { job.off = true; x.currentTarget.disabled = true; };
          const vid = V.id;
          let m;
          try { m = await vm.uploadFile(vid, f, bar, job); }
          catch (err) { if (job.off) return say(`<p class="hint">Stopped. ${esc2(name)} wasn't added.</p>`); throw err; }
          finally { V.copying = null; }
          const len = r3(inf.secs);
          closeDlg();
          addClips([newClip("vid", {m, name, len, out: r3(Math.min(len, room)), sound: inf.sound})], vid);
          if (len > room + 0.05) toast(`Only the first ${tm(room)} of ${name} fits: a video can be up to 10 minutes long.`);
        } catch (err) { say(`<p class="sc-err">${esc2(couldntDo(`add ${name}`, err))}</p>`); }
        finally { if (btn.isConnected) btn.disabled = false; }
      };
      return;
    }
    if (tab === "pics") {
      let got;
      try { got = (await api("/api/studio/edit/pictures")).pictures || []; } catch (e) { if (still()) body.innerHTML = `<p class="sc-err">${esc2(couldntDo("list your pictures", e))}</p>`; return; }
      if (!still()) return;
      const people = [...(window.data?.sims || []), ...(window.data?.pets || [])];
      const nameOf = g => people.find(s => s.guid === g)?.first || "";
      const who = k => { const n = k.guids.map(nameOf).filter(Boolean); return n.length > 2 ? `${n.slice(0, -1).join(", ")} and ${n.at(-1)}` : n.join(" and ") || "A picture"; };
      const picked = new Set();
      body.innerHTML = `<div class="sc-tools ve-pictools"><button type="button" class="btn small" id="vePcBtn">A picture from this PC…</button><input type="file" id="vePcIn" accept="image/png, image/jpeg, image/webp" hidden>${got.length ? `<span class="hint">Click to choose several</span>` : ""}</div>`
        + (got.length ? `<div class="ve-tiles">${got.map(k => `<button type="button" class="ve-tile" data-ve-pic="${k.id}" data-name="${esc2(who(k))}" aria-pressed="false"><img src="/api/studio/picture?id=${k.id}" alt="" loading="lazy"><span><b>${esc2(who(k))}</b><small>${esc2(when(k.made))}</small></span></button>`).join("")}</div>`
          : `<p class="hint">No pictures kept yet. Keep one with Save picture or video in Scene.</p>`)
        + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="vePicGo" disabled>Add</button></div>`;
      const go = body.querySelector("#vePicGo");
      body.onclick = async e => {
        const t = e.target.closest("[data-ve-pic]");
        if (t) {
          const id = t.dataset.vePic;
          if (picked.has(id)) picked.delete(id); else picked.add(id);
          t.setAttribute("aria-pressed", picked.has(id)); t.classList.toggle("on", picked.has(id));
          go.disabled = !picked.size; go.textContent = picked.size > 1 ? `Add ${picked.size}` : "Add";
          return;
        }
        if (e.target.closest("#vePcBtn")) return body.querySelector("#vePcIn").click();
        if (e.target.closest("#vePicGo") && picked.size) {
          go.disabled = true; go.textContent = "Adding…";
          const out = [], vid = V.id;
          try {
            for (const id of [...body.querySelectorAll("[data-ve-pic]")].map(x => x.dataset.vePic).filter(x => picked.has(x))) {
              const r = await api("/api/studio/edit/picture", {id: vid, kept: id});
              out.push(newClip("pic", {m: r.m, cam: "in", name: body.querySelector(`[data-ve-pic="${id}"]`).dataset.name.slice(0, 120)}));
            }
          } catch (err) { toast(couldntDo("add the picture", err), true); }
          closeDlg();
          addClips(out, vid);
        }
      };
      body.querySelector("#vePcIn").onchange = async e => {
        const f = e.target.files[0];
        e.target.value = "";
        if (!f) return;
        try {
          const vid = V.id, data = await pictureData(f);
          const r = await api("/api/studio/edit/picture", {id: vid, data});
          closeDlg();
          addClips([newClip("pic", {m: r.m, cam: "in", name: f.name.replace(/\.[^.]+$/, "").replace(/[\x00-\x1f\x7f]/g, "").slice(0, 120)})], vid);
        } catch (err) { toast(couldntDo("add the picture", err), true); }
      };
      return;
    }
    if (tab === "title") {
      body.innerHTML = fld("Words", `<input type="text" id="veTitleIn" maxlength="120" value="" placeholder="The Baldwins at home">`)
        + `<p class="hint" id="veTitleNone" role="status" hidden>Type the words first.</p>`
        + `<div class="ve-titlekinds"><button type="button" class="ve-tkind" data-ve-title="over"><b>Over the picture</b><small>Words over the clips at the red line, for 3 seconds</small></button>`
        + `<button type="button" class="ve-tkind" data-ve-title="card"><b>A title card</b><small>Words on a plain background, a clip of its own of 4 seconds</small></button></div>`;
      body.onclick = e => {
        const b = e.target.closest("[data-ve-title]");
        if (!b) return;
        const text = body.querySelector("#veTitleIn").value.replace(/[\x00-\x1f\x7f]/g, "").trim().slice(0, 120);
        if (!text) { body.querySelector("#veTitleNone").hidden = false; return body.querySelector("#veTitleIn").focus(); }   // (plan 264: "Your words" went into the video)
        closeDlg();
        if (b.dataset.veTitle === "card") return addClips([newClip("card", {name: text, text, text2: "", font: "plain", colour: "white", bg: "black"})]);
        const at = r3(clamp(V.t, 0, 597));
        const ti = {id: newId(), at, dur: 3, text, text2: "", style: "low", font: "plain", colour: "white", fade: true};
        change(p => { p.titles.push(ti); });
        select("title", ti.id);
      };
      return;
    }
    if (tab === "timeline") {   // (Phase 5, P3)
      const people = (data?.sims || []).filter(s => s.first && !s.species).sort((a, b) => (a.first + a.last).localeCompare(b.first + b.last));
      const fams = (data?.families || []).filter(f => f.household && f.members?.length).sort((a, b) => a.name.localeCompare(b.name));
      const legacy = legacyCards().length > 0, pick = store.get("veTlWho", "");
      const opt = (v, t) => `<option value="${esc2(v)}"${v === pick ? " selected" : ""}>${esc2(t)}</option>`;
      body.innerHTML = `<div class="sc-two">` + fld("Whose story", `<select id="veTlWho">${legacy ? opt("legacy", "The legacy: one card per heir") : ""}`
          + (fams.length ? `<optgroup label="Households">${fams.map(f => opt("family:" + f.id, f.name)).join("")}</optgroup>` : "")
          + `<optgroup label="Sims">${people.map(s => opt(s.guid, `${s.first} ${s.last || ""}`.trim())).join("")}</optgroup></select>`) + `</div>`
        + `<div class="sc-two" id="veTlDates">` + fld("From", `<input type="date" id="veTlFrom">`) + fld("To", `<input type="date" id="veTlTo">`) + `</div>`
        + `<p class="hint">Each event becomes a title card of its own, oldest first. Leave the dates empty for all of it.</p>`
        + `<div id="veTlList" class="ve-tllist" aria-live="polite"></div><div class="sc-dlg-end"><button type="button" class="btn primary" id="veTlGo" disabled>Add</button></div>`;
      const who = body.querySelector("#veTlWho"), list = body.querySelector("#veTlList"), go = body.querySelector("#veTlGo");
      let cards = [], n = 0;
      const day = (id, end) => { const v = body.querySelector(id).value; return v ? new Date(v + (end ? "T23:59:59" : "T00:00:00")).getTime() / 1000 : end ? Infinity : 0; };
      const show = async () => {
        const me = ++n, w = who.value;
        store.set("veTlWho", w);
        body.querySelector("#veTlDates").hidden = w === "legacy";
        list.innerHTML = loadingHtml("Reading the Timeline"); go.disabled = true;
        try {
          if (w === "legacy") cards = legacyCards();
          else {
            const fam = w.startsWith("family:") && fams.find(f => "family:" + f.id === w), members = new Set(fam ? fam.members : [w]);
            const got = await api(`/api/hood/${encodeURIComponent(current)}/history?limit=2000${fam ? "" : "&subject=" + encodeURIComponent(w)}`);
            const first = new Map((data?.sims || []).map(s => [s.guid, s.first]));
            cards = timelineCards((got.changes || []).filter(c => members.has(c.subject)), g => first.get(g) || "", day("#veTlFrom"), day("#veTlTo", true));
          }
        } catch (e) { if (me === n) list.innerHTML = `<p class="sc-err">${esc2(couldntDo("read the Timeline", e))}</p>`; return; }
        if (me !== n || !list.isConnected) return;
        const more = cards.length > TL_MAX;
        cards = cards.slice(0, TL_MAX);
        list.innerHTML = cards.length ? `<ol class="ve-tlcards">${cards.map(c => `<li><b>${esc2(c.text)}</b>${c.text2 ? ` <small>${esc2(c.text2)}</small>` : ""}</li>`).join("")}</ol>`
            + (more ? `<p class="hint">Only the first ${TL_MAX} fit; choose a shorter stretch of time for the rest.</p>` : "")
          : `<p class="hint">Nothing on the Timeline ${w === "legacy" ? "for the legacy yet" : "in that time"}: births, growing up, weddings, promotions and goals become cards.</p>`;
        go.disabled = !cards.length; go.textContent = cards.length > 1 ? `Add ${cards.length} title cards` : "Add";
      };
      who.onchange = show;
      body.querySelector("#veTlFrom").onchange = show; body.querySelector("#veTlTo").onchange = show;
      go.onclick = () => {
        const room = Math.floor(roomLeft() / 4);   // (a video is 10 minutes at most)
        if (!cards.length) return;
        if (room < cards.length) return toast(room > 0 ? `Couldn't add ${cards.length} title cards: only ${room} more fit in a video of up to 10 minutes. Try a shorter stretch of time.` : "Couldn't add the cards: the video is already 10 minutes long. Try taking a clip out.", true);
        closeDlg();
        addClips(cards.map(c => newClip("card", {name: c.text, text: c.text, text2: c.text2, font: "plain", colour: "white", bg: "black"})));
      };
      if (who.options.length) show(); else list.innerHTML = `<p class="hint">No Sims in this neighbourhood yet.</p>`;
      return;
    }
    // music and sound: the game's own or the player's own, as Scene lists them
    body.innerHTML = `<div class="sc-seg" role="tablist" aria-label="Where the sound comes from"><button type="button" class="chip-btn" data-ve-snd="game">The game's</button><button type="button" class="chip-btn" data-ve-snd="own">Your own</button></div><div id="veSndBody"></div>`;
    const sb = body.querySelector("#veSndBody");
    let hear = null;
    const stopHear = () => { if (hear) { hear.pause(); hear.removeAttribute("src"); hear.load(); hear = null; } };
    const use = async (src, name, row) => {
      stopHear();
      let len;
      try { len = r3(await probe(soundSrcUrl(src), "audio")); } catch (err) { return toast(couldntDo("add that sound", err), true); }
      if (!(len >= 0.1)) return toast("Couldn't add that sound: it's shorter than a tenth of a second. Try another.", true);
      // (music on an empty music row starts with the video; either stops where the video ends, when it's longer)
      const total = layout(P()).total, at = r3(clamp(row === "music" && !P().sounds.some(x => x.row === "music") ? 0 : V.t, 0, 599.9));
      const s = {id: newId(), row, src, name: name.slice(0, 120), at, in: 0, dur: r3(Math.max(0.1, Math.min(len, 600 - at, total > at + 0.5 ? total - at : len))), len, vol: 0.8, fade: true};
      closeDlg();
      change(p => { p.sounds.push(s); });
      select("sound", s.id);
    };
    const listen = src => { stopHear(); hear = new Audio(soundSrcUrl(src)); hear.play().catch(() => toast("Couldn't play that sound: this window can't play that kind of file.", true)); };
    sb.onclick = e => {
      const h = e.target.closest("[data-ve-hear]"), u = e.target.closest("[data-ve-use]");
      if (h) listen(h.dataset.veHear);
      if (u) use(u.dataset.veUse, u.dataset.name, u.dataset.row);
    };
    const sndTab = async which => {
      store.set("veSndTab", which);
      body.querySelectorAll("[data-ve-snd]").forEach(b => { const on = b.dataset.veSnd === which; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
      sb.innerHTML = loadingHtml();
      if (which === "own") {
        let own;
        try { own = (await api("/api/studio/mysounds")).sounds || []; } catch (e) { sb.innerHTML = `<p class="sc-err">${esc2(couldntDo("list your sounds", e))}</p>`; return; }
        sb.innerHTML = own.length ? `<div class="sc-sndlist">${own.map(x => `<div class="sc-sndrow"><button type="button" class="btn small" data-ve-hear="own:${x.id}">Play</button><span>${esc2(x.name)}</span><button type="button" class="btn small primary" data-ve-use="own:${x.id}" data-name="${esc2(x.name)}" data-row="music">Use</button></div>`).join("")}</div>`
          : `<p class="hint">None yet.</p>`;
        // (plan 261) added here as well as in Scene; they're the same list
        sb.insertAdjacentHTML("beforeend", `<div class="sc-tools"><button type="button" class="btn small" id="veOwnBtn">Add a sound file…</button><input type="file" id="veOwnIn" accept="audio/wav, audio/mpeg, audio/ogg, audio/mp4, audio/webm, .wav, .mp3, .ogg, .m4a, .webm" hidden></div>`
          + `<p class="hint">WAV, MP3, OGG or M4A, about 3 MB at most.</p>`);
        const own1 = sb.querySelector("#veOwnIn"), btn = sb.querySelector("#veOwnBtn");
        btn.onclick = () => own1.click();
        own1.onchange = async () => {
          const f = own1.files[0]; own1.value = "";
          if (!f) return;
          btn.disabled = true;
          try { await window.StudioScene.kit.keepSound(f, f.name.replace(/\.[^.]+$/, "")); toast("Added"); if (btn.isConnected) sndTab("own"); }
          catch (e) { btn.disabled = false; toast(couldntDo("add that sound", e), true); }
        };
        return;
      }
      let sets;
      try { sets = (await api("/api/studio/sounds")).sets || []; } catch (e) { sb.innerHTML = `<p class="sc-err">${esc2(couldntDo("list the game's sounds", e))}</p>`; return; }
      if (!sets.length) { sb.innerHTML = `<p class="hint">The tracker didn't find the game's sound files.</p>`; return; }
      const pick = store.get("veSndSet", ""), cur = sets.find(x => x.key === pick) || sets.find(x => x.group === "music") || sets[0];
      sb.innerHTML = fld("Sounds", `<select id="veSndSet">${[["music", "Music"], ["sfx", "Sound effects"], ["other", "Other"], ["voice", "Voices"]].map(([k, t]) => [t, sets.filter(x => (x.group || "other") === k)]).filter(g => g[1].length)   // (plan 264: the music first, under its own heading)
        .map(([t, l]) => `<optgroup label="${t}">${l.map(x => `<option value="${esc2(x.key)}"${x === cur ? " selected" : ""}>${esc2(x.label)}: ${Number(x.count || 0).toLocaleString("en-GB")}</option>`).join("")}</optgroup>`).join("")}</select>`)
        + `<div id="veSndClips" class="sc-sndlist"></div><p class="hint">The game doesn't name its sounds, so they're numbered; play a few to find one.</p>`;
      const clipsOf = async (set, page) => {
        const el = sb.querySelector("#veSndClips");
        if (!el) return;
        let got = set.clips;
        if (!got) {
          el.innerHTML = loadingHtml();
          try { const j = await api(`/api/studio/sounds/${set.key}.json`); got = set.clips = j.clips || []; }
          catch (e) { el.innerHTML = `<p class="sc-err">${esc2(couldntDo("list those sounds", e))}</p>`; return; }
        }
        const per = 30, pages = Math.max(1, Math.ceil(got.length / per)), pg = clamp(page, 0, pages - 1), row = set.group === "music" ? "music" : "sounds";
        el.innerHTML = got.slice(pg * per, pg * per + per).map(([c], k) => {
          const n = pg * per + k + 1, src = `game:${set.key}:${c}`;
          return `<div class="sc-sndrow"><button type="button" class="btn small" data-ve-hear="${esc2(src)}">Play</button><span>Number ${n}</span><button type="button" class="btn small primary" data-ve-use="${esc2(src)}" data-name="${esc2(`${set.label}, number ${n}`)}" data-row="${row}">Use</button></div>`;
        }).join("") + (pages > 1 ? `<div class="sc-tools"><button type="button" class="btn small" data-ve-pg="${pg - 1}"${pg ? "" : " disabled"}>Earlier</button><span>${pg + 1} of ${pages}</span><button type="button" class="btn small" data-ve-pg="${pg + 1}"${pg < pages - 1 ? "" : " disabled"}>Later</button></div>` : "");
        el.querySelectorAll("[data-ve-pg]").forEach(b => { b.onclick = () => clipsOf(set, +b.dataset.vePg); });
      };
      const sel = sb.querySelector("#veSndSet");
      sel.onchange = () => { store.set("veSndSet", sel.value); clipsOf(sets.find(x => x.key === sel.value), 0); };
      clipsOf(cur, 0);
    };
    body.querySelector(".sc-seg").onclick = e => { const b = e.target.closest("[data-ve-snd]"); if (b) sndTab(b.dataset.veSnd); };
    new MutationObserver((_, ob) => { if (!sb.isConnected) { stopHear(); ob.disconnect(); } }).observe($v("#veDialog"), {childList: true});
    sndTab(store.get("veSndTab", "game"));
  }
  // how long a video or sound is, from its own file
  function probe(url, kind) {
    return new Promise((ok, no) => {
      const el = document.createElement(kind);
      const end = () => { el.removeAttribute("src"); el.load(); };
      const to = setTimeout(() => { end(); no(new Error("its length couldn't be read")); }, 15000);
      el.preload = "metadata";
      el.onloadedmetadata = () => { clearTimeout(to); const d = el.duration; end(); if (Number.isFinite(d) && d > 0) ok(Math.min(3600, d)); else no(new Error("its length couldn't be read")); };
      el.onerror = () => { clearTimeout(to); end(); no(never("this window can't read it")); };
      el.src = url;
    });
  }
  // a picture from the PC: at most 2,560 pixels across, as a JPEG small enough to send in one piece
  async function pictureData(file) {
    if (file.size > 60e6) throw never("it's bigger than 60 MB");
    let bmp;
    try { bmp = await createImageBitmap(file); } catch { throw never("it isn't a picture this window can read"); }
    try {
      for (const [side, q] of [[2560, 0.9], [2048, 0.85], [1600, 0.8]]) {
        const k = Math.min(1, side / Math.max(bmp.width, bmp.height)), cv = document.createElement("canvas");
        cv.width = Math.max(1, Math.round(bmp.width * k)); cv.height = Math.max(1, Math.round(bmp.height * k));
        cv.getContext("2d").drawImage(bmp, 0, 0, cv.width, cv.height);
        const b64 = cv.toDataURL("image/jpeg", q).split(",")[1] || "";
        if (b64.length < 3_300_000) return b64;
      }
    } finally { bmp.close?.(); }
    throw new Error("it's too big to send");
  }
  // a saved scene, drawn by the video maker into a clip (it closes the editor, draws the scene in Scene and opens
  // the editor again with the clip at the end)
  async function fromScene(sceneId) {
    const vm = window.StudioVideoMake;
    if (!vm?.fromSavedScene) return toast("Couldn't add that scene: the video maker didn't load. Try again.", true);
    closeDlg();
    if (!await flush()) return;
    try { await vm.fromSavedScene(V.id, sceneId, insertIndex(V.t)); } catch (e) { toast(couldntDo("add that scene", e), true); }
  }

  // ---------------------------------------------------------------- making the video
  function makeDialog() {
    if (!P().clips.length) return toast("Add a clip first.");
    const p = P(), out = V.out?.file ? V.out.file : "";
    dlg("Make the video", fld("Size", `<select id="veMkSize">${opts({720: "720p, a smaller file", 1080: "1080p, sharper"}, p.size)}</select>`)
      + fld("Name", `<input type="text" id="veMkName" maxlength="80" value="${esc2(p.name)}">`)
      + `<div id="veMkBody">${out ? `<p class="hint">Last made: ${esc2(out)}. <a href="/api/studio/edit/file?id=${V.id}" download="${esc2(out)}" title="It goes where your browser keeps downloads">Save the video…</a></p>` : ""}`
      + `<p class="hint">It's ${tm(layout(p).total)} long. Making it takes a little longer than that; the window needs to stay open.</p></div>`
      + `<div class="sc-dlg-end" id="veMkEnd"><button type="button" class="btn" data-ve-cancel>Cancel</button><button type="button" class="btn primary" id="veMkGo">Make the video</button></div>`, box => {
      box.querySelector("[data-ve-cancel]").onclick = () => closeDlg();
      box.querySelector("#veMkGo").onclick = () => makeRun(box);
    });
  }
  async function makeRun(box) {
    const size = box.querySelector("#veMkSize").value, name = box.querySelector("#veMkName").value.replace(/[\x00-\x1f\x7f]/g, "").trim() || P().name || "My video";
    if (size !== P().size || name !== P().name) change(p => { p.size = size; p.name = name; });
    const body = box.querySelector("#veMkBody"), end = box.querySelector("#veMkEnd");
    const xBtn = box.querySelector("[data-ve-x]"), lockX = on => { if (xBtn) { xBtn.setAttribute("aria-disabled", on); xBtn.title = on ? "Stop it first" : ""; } };   // (8.35: × did nothing while it made)
    const bad = e => { V.job = null; lockX(false); body.innerHTML = `<p class="sc-err">${esc2(couldntDo("make the video", e))}</p>`; end.innerHTML = `<button type="button" class="btn" data-ve-cancel>Close</button><button type="button" class="btn primary" id="veMkGo">Make the video</button>`; wireEnd(); };
    const wireEnd = () => { end.querySelector("[data-ve-cancel]").onclick = () => closeDlg(); end.querySelector("#veMkGo").onclick = () => makeRun(box); };
    const vm = window.StudioVideoMake;
    if (!vm?.make) return bad(new Error("the video maker didn't load"));
    if (!await flush()) return bad(new Error("the video couldn't be saved first"));
    box.querySelectorAll("#veMkSize, #veMkName").forEach(x => { x.disabled = true; });
    const job = V.job = {off: false, done: false};   // (off: Stop was pressed; the video maker stops at its next frame)
    lockX(true);
    const say = (pct, text) => {
      if (V.job !== job) return;
      const el = box.querySelector("#veMkProg");
      if (el) el.innerHTML = typeof progHtml === "function" ? progHtml(pct, text) : esc2(`${text || "Making it"}, ${Math.round(pct || 0)}%`);
    };
    body.innerHTML = `<div id="veMkProg"></div><p class="hint">Keep this window open until it's done.</p>`;
    end.innerHTML = `<button type="button" class="btn" id="veMkStop">Stop</button>`;
    end.querySelector("#veMkStop").onclick = () => { job.off = true; end.querySelector("#veMkStop").disabled = true; say(null, "Stopping…"); };
    say(0, "Getting ready");
    let file;
    try { file = await vm.make({id: V.id, project: JSON.parse(JSON.stringify(P())), size, name, job, say}); }
    catch (e) { job.done = true; return bad(e); }
    job.done = true; V.job = null; lockX(false);
    if (!box.isConnected) {   // (its box gone meanwhile: saved all the same)
      if (!file) return;
      const a = Object.assign(document.createElement("a"), {href: `/api/studio/edit/file?id=${V.id}`, download: file});
      StudioVideos.download(a);
      return toast(`Made and saved ${file} where your browser keeps downloads.`);
    }
    if (!file) {   // (plan 137: what's done is kept, and an unchanged video carries on from it)
      const part = job.kept > 0;
      body.innerHTML = `<p class="hint">${part ? `Stopped. The part already made is kept (${Math.max(1, Math.floor(100 * job.kept))}%): carry on any time, unless you change the video first.` : "Stopped before anything was made."}</p>`;
      end.innerHTML = `<button type="button" class="btn" data-ve-cancel>Close</button><button type="button" class="btn primary" id="veMkGo">${part ? "Carry on" : "Make the video"}</button>`;
      box.querySelectorAll("#veMkSize, #veMkName").forEach(x => { x.disabled = false; });
      return wireEnd();
    }
    V.out = {...(V.out || {}), file};
    // (8.37, item 36) saved as soon as it's made, where the browser keeps downloads; another copy on the button
    body.innerHTML = `<p>Made and saved <b>${esc2(file)}</b> where your browser keeps downloads.</p>`;
    end.innerHTML = `<button type="button" class="btn" id="veMkGo">Make it again</button><a class="btn" id="veMkSave" href="/api/studio/edit/file?id=${V.id}" download="${esc2(file)}" title="It goes where your browser keeps downloads">Save another copy…</a>`
      + `<button type="button" class="btn primary" data-ve-cancel>Done</button>`;
    box.querySelectorAll("#veMkSize, #veMkName").forEach(x => { x.disabled = false; });
    end.querySelector("#veMkGo").onclick = () => makeRun(box);
    end.querySelector("[data-ve-cancel]").onclick = () => closeDlg();
    end.querySelector("#veMkSave").addEventListener("click", () => toast(`Saving “${file}” where your browser keeps downloads.`));   // (8.35)
    StudioVideos.download(end.querySelector("#veMkSave").cloneNode());
    end.querySelector("[data-ve-cancel]").focus();
  }

  // ---------------------------------------------------------------- Help: a short tour
  const TOUR = [
    {at: "#veScreen", title: "The picture", text: "Your video as it will look. Space plays and pauses; the arrow keys step a frame at a time."},
    {at: "#veAdd", title: "Add", text: "Saved scenes, music videos, pictures, titles, music and sounds. To add a moment from Scene, use Add to my video in Scene's Save picture or video."},
    {at: "#veRows .ve-pic", title: "The clips", text: "They play in order. Drag a clip to move it, or drag its ends to use less of it; titles stay with the clip under them. Split cuts one in two at the red line, and [ and ] trim to it."},
    {at: "#veRows .ve-join, #veRows .ve-pic", title: "Joins", text: "The small square between two clips: click it to choose a cut, a cross-fade, a slide or a fade through black or white."},
    {at: "#vePanel", title: "Changing things", text: "Click a clip, a title or a sound to change it here. With nothing selected, this sets up the whole video."},
    {at: "#veMake", title: "Make the video", text: "Puts it all together as one MP4 file and saves it where your browser keeps downloads."}];
  function tourStart() { closeMenu(); closePop(); V.tour = {i: 0, back: document.activeElement}; tourShow(); }
  function tourShow() {
    const card = $v("#veTour"), st = TOUR[V.tour.i], last = V.tour.i === TOUR.length - 1;
    V.el.querySelectorAll(".ve-tour-on").forEach(x => x.classList.remove("ve-tour-on"));
    const target = st.at.split(",").map(s => $v(s.trim())).find(x => x && x.getClientRects().length);
    target?.classList.add("ve-tour-on");
    card.innerHTML = `<div class="ve-tourn">The video editor · ${V.tour.i + 1} of ${TOUR.length}</div><h3 id="veTourT">${st.title}</h3><p>${st.text}</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn link small" id="veTourEnd">${last ? "Close" : "End the tour"}</button>${V.tour.i ? `<button type="button" class="btn small" id="veTourBack">Back</button>` : ""}`
      + `<button type="button" class="btn small primary" id="veTourNext">${last ? "Finish" : "Next"}</button></div>`;
    card.hidden = false;
    card.querySelector("#veTourNext").onclick = () => tourGo(1);
    card.querySelector("#veTourEnd").onclick = () => tourEnd();
    card.querySelector("#veTourBack")?.addEventListener("click", () => tourGo(-1));
    card.querySelector("#veTourNext").focus();
  }
  function tourGo(d) {
    if (!V.tour) return;
    if (V.tour.i + d >= TOUR.length) return tourEnd();
    V.tour.i = Math.max(0, V.tour.i + d);
    tourShow();
  }
  function tourEnd() {
    if (!V.tour || !V.el) return;
    const back = V.tour.back;
    V.tour = null;
    V.el.querySelectorAll(".ve-tour-on").forEach(x => x.classList.remove("ve-tour-on"));
    $v("#veTour").hidden = true;
    (back?.isConnected && back.offsetParent !== null ? back : V.el).focus({preventScroll: true});
  }
  function tourKey(e) {
    if (e.key === "Escape") { e.preventDefault(); tourEnd(); return true; }
    if (e.target.closest?.("#veTour") && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); tourGo(e.key === "ArrowRight" ? 1 : -1); return true; }
    return false;
  }

  // ---------------------------------------------------------------- what other parts use
// include videoedit/effects.js
// include videoedit/beat.js
// include videoedit/editing.js
  const StudioVideos = window.StudioVideos = {
    open, close, list, place, focus: () => V.el?.focus({preventScroll: true}),
    download: a => a.click(),   // (8.37, item 36: the made video saved at once; the page checks stand in for it)
    layout, drawAt, mediaUrl, clipGain, soundGain, pairGain, moving, lenOf, rateOf,
    replacing: null,
    get isOpen() { return !!(V.open && V.el?.isConnected && !V.el.hidden); },
    get lastId() { return store.get("veLast", "") || ""; },
    // (for the page checks)
    get state() { return V; },
    kit: {undo, redo, split, duplicate, removeSel, select, seek, play, pause, flush, addClips, newClip, change, insertIndex, addDialog, makeDialog, tourStart, openPop, joinAct, timelineCards, legacyCards,
          follow, trimAt, zoomTo, wholeVideo, manyToggle, manyNudge, snapBy, splitTarget, varyAdd, pairOn, pairOff, beatCut, allBeats},
  };
})();
