/* Make for the game: hair made from a photo (29 Dec 2026; studio/hairkit.py, studio/madehair.py, server_parts/photo_hair.py).
   Opened by maker.js for its "photohair" card, with the maker's own helpers as K. The page finds the face and the hair in the photo with the models it
   already has, and sends a square of the photo round the head to the tracker on this PC, which makes the hair in a program of its own (the hair maker,
   an optional download) and gives back a picture of it from four sides. Nothing leaves the PC. */
"use strict";
(() => {
  if (window.StudioPhotoHair) return;
  const KINDS = [["straight", "Straight"], ["wavy", "Wavy"], ["curly", "Loose curls"], ["tight", "Tight curls"], ["afro", "Afro"], ["braids", "Braids"]];
  const DOING = {starting: "Starting", head: "Reading the Sims' heads", read: "Reading the photo", load: "Loading the hair maker", shape: "Making the shape", surface: "Making the shape",
                 processor: "Starting again without the graphics card", fit: "Fitting it to a Sim's head", strands: "Laying the strands", ages: "Fitting it to every age", done: "Finishing"};
  const SIDE = 1024, ROUND = 10.4;   // (the square sent, and how many eye-widths of the photo it shows: as the photos the hair maker was tried on)
  const OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109];
  let K = null, Z = null, timer = 0;
  const fresh = () => ({info: null, err: "", src: null, faces: [], pick: 0, sex: 0, kind: "", up: false, share: null, cut: null, note: "", reading: "", job: null, view: "", made: "", madeAs: "",
                        name: "", msg: "", busy: false, check: null, processor: false});
  const here = () => K.M.open && K.M.kind === "photohair", $ = s => K.$m(s);

  async function info() {
    const z = Z;
    let got;
    try { got = await K.api("/api/studio/photohair.json"); } catch (e) { got = {error: couldnt("open it", e)}; }
    if (z !== Z || !here()) return null;
    if (got.error) { z.err = got.error; K.draw(); return null; }
    z.info = got;
    return got;
  }
  // what's running (the download, or a hair) looked at again until it's done
  async function follow() {
    clearTimeout(timer);
    const z = Z, got = await info();
    if (!got) return;
    // (2324) a hair this page doesn't know of: one still being made, or done or failed (2328) while nobody looked. Shown as if it were asked for here, without its photo
    if (!z.job && !z.busy && !z.src && !z.reading && !z.made && got.job.job && (got.job.state === "running" || got.job.unseen)) { z.job = got.job.job; z.madeAsNext = asked(); K.M.dirty = true; }
    if (z.job && got.job.job === z.job) {
      if (got.job.state === "done") { z.job = null; await show(got.job.job); return; }
      if (got.job.state === "error") { z.job = null; z.msg = K.errP(`Couldn't make the hair: ${got.job.error}.`); }
      if (got.job.state === "stopped") { z.job = null; z.msg = ""; }
      if (!z.job && !z.src && !z.made) K.M.dirty = false;   // (2329: one from before a reload, failed or stopped: nothing's left here to lose)
    }
    K.draw();
    clearTimeout(timer);
    if (got.kit.getting.state === "running" || z.job) timer = setTimeout(follow, z.job ? 700 : 1500);
  }
  async function show(job) {
    const z = Z;
    let got;
    try { got = await K.api(`/api/studio/photohair/view.json?job=${job}`); } catch (e) { got = {error: couldnt("show it", e)}; }
    if (z !== Z || !here()) return;
    z.busy = false;
    if (got.error) z.msg = K.errP(got.error);
    else { z.view = got.png; z.made = job; z.madeAs = z.madeAsNext || asked(); z.msg = ""; z.check = null; K.M.dirty = true; }
    K.draw();
  }
  const asked = () => JSON.stringify([Z.pick, Z.sex, Z.kind, Z.up]);

  function draw(body, k) {
    K = k;
    if (!Z || K.M.photoHairNew) {
      K.M.photoHairNew = false;
      if (Z?.job) K.M.dirty = true; else Z = fresh();   // (2324: come back to while its hair is being made, or since it was)
      follow();
    }
    body.innerHTML = !Z.info ? `<div class="mk-decor">${Z.err ? K.errP(Z.err) : K.progHtml(null, "Starting")}</div>` : form();
    wire(body.firstElementChild);
    paint();
  }
  const seg = (name, list, on, label) => `<div class="mk-seg" role="group" aria-label="${label}">${list.map(([v, w]) => `<button type="button" class="chip-btn${on === v ? " on" : ""}" aria-pressed="${on === v}" data-ph-${name}="${v}">${w}</button>`).join("")}</div>`;
  function kitHtml() {
    const k = Z.info.kit, g = k.getting;
    if (k.here) return "";
    if (!k.offered) return K.say("The hair maker isn't offered yet.");
    return `<div id="phKit">${K.say(`The hair maker isn't on this PC yet. It's a ${k.gb} GB download from the tracker's GitHub and takes ${k.disk_gb} GB of space.`)}`
      + `<details class="mk-more"><summary>More about this</summary>${K.say("It runs on this PC, and your photos never leave it. It's quickest with a graphics card that has 8 GB of memory or more: about a minute a hair. Without one it takes about twenty minutes.")}`
      + K.say("It's TripoSG (VAST, MIT licence) with the DINOv2 picture reader (Meta, Apache 2.0) and the YuNet face finder (MIT), and a Python of its own to run them, all kept in the tracker's data.") + `</details>`
      + (g.state === "running" ? K.progHtml(Math.round((g.progress || 0) * 100), "Downloading the hair maker") + `<p><button type="button" class="btn small" id="phStopGet" title="What's here already is kept">Stop</button></p>`
        : `<p><button type="button" class="btn small primary" id="phGet">Get the hair maker (${k.gb} GB)</button></p>`)
      + (g.state === "error" ? K.errP(g.error) : "") + `</div>`;
  }
  function form() {
    const I = Z.info, ok = I.kit.here, run = Z.job && I.job, dis = Z.busy || Z.job ? " disabled" : "", ready = Z.cut && Z.sex && Z.kind;
    const many = Z.faces.length > 1 ? `<label class="sc-field"><span>Whose hair</span><select id="phFace"${dis}>${Z.faces.map((_, i) => `<option value="${i}"${i === Z.pick ? " selected" : ""}>Person ${i + 1}</option>`).join("")}</select></label>` : "";
    const c = Z.check, stale = Z.made && Z.madeAs !== asked();
    const going = !run ? "" : K.progHtml(run.progress, DOING[run.what] || "Making the hair") + (run.notes?.includes("processor") ? K.say("The graphics card couldn't do it, so the processor is: about twenty minutes.") : "")
      + `<p><button type="button" class="btn small" id="phStop">Stop</button></p>`;
    return `<div class="mk-decor mk-photohair"><div class="mk-tb-form"><p class="hint">A new hairstyle made from the hair in your photo, in its own colour, for every age. Your photo stays on this PC.</p>`
      + kitHtml()
      + (ok ? `<p><label class="btn small mk-file${dis ? " off" : ""}">${Z.src ? "Another photo…" : "Open a photo…"}<input type="file" id="phFile" accept="image/png,image/jpeg,image/webp" hidden${dis}></label></p>`
        + (Z.src || Z.job || Z.made ? "" : `<p class="hint">Best is a clear photo from the front with all of the hair in it, and nothing on the head.</p>`)
        + (Z.reading ? K.progHtml(null, Z.reading) : "") + many + (Z.note ? K.say(Z.note) : "")
        + (Z.cut ? `<div class="sc-field"><span>For</span>${seg("sex", [[1, "Women"], [2, "Men"]], Z.sex, "Who the hair is for")}</div>`
          + `<label class="sc-field"><span>Hair</span><select id="phKind"${dis}>${Z.kind ? "" : `<option value="">Choose</option>`}${KINDS.map(([v, w]) => `<option value="${v}"${Z.kind === v ? " selected" : ""}>${w}</option>`).join("")}</select></label>`
          + `<label class="sc-check"><input type="checkbox" id="phUp"${Z.up ? " checked" : ""}${dis}> It's tied up</label>`
          + (going || `<p><button type="button" class="btn small${Z.made && !stale ? "" : " primary"}" id="phMake"${dis || (ready ? "" : " disabled")}>${Z.made ? "Make it again" : "Make the hair"}</button></p>`
              + (ready || Z.job ? "" : `<p class="hint">${!Z.sex ? "Choose who it's for first." : "Choose what kind of hair it is first."}</p>`))
          : going) : "")
      + (Z.made && !run ? `<label class="sc-field"><span>Name</span><input type="text" id="phName" maxlength="40" value="${K.esc(Z.name)}" autocomplete="off" placeholder="Hairstyle"></label>`
        + (stale ? K.say("Make it again to see what you've changed.") : "")
        + `<p><button type="button" class="btn small subtle" id="phCheck" title="Makes it and checks it as the game would read it"${dis}>Check only</button> `
        + `<button type="button" class="btn small primary" id="phPut" title="Saves it into Downloads; the game must be closed"${Z.busy || !I.tested ? " disabled" : ""}>Put in the game…</button></p>`
        + (I.tested ? "" : K.say("Hair from a photo is made and checked here, but can't go in the game until it's passed a test in the game itself.")) : "")
      + (Z.msg || "") + (c ? (c.ok ? K.say(`Checked: ${Math.max(1, Math.round(c.size / 1048576))} MB, ${agesSay(c.ages)}, filed under ${c.colour} hair.${K.plainLine(c)}`) : c.problems.map(K.errP).join("")) : "")
      + (ok && !Z.job ? `<details class="mk-more"><summary>The hair maker</summary><label class="sc-check"><input type="checkbox" id="phCpu"${Z.processor ? " checked" : ""}> Don't use the graphics card (about twenty minutes)</label>`
        + `<p><button type="button" class="btn small" id="phRemove" title="Hair already in the game stays">Remove it from this PC (${I.kit.disk_gb} GB)</button></p></details>` : "")
      + `</div><div class="mk-tb-view">${Z.view ? `<img id="phView" src="${Z.view}" alt="The hair on a Sim's head from the front, the side and the back">`
        + `<p class="hint">A plain drawing: the game shades it, and it moves on a Sim.</p>` : ""}`
      + (Z.cut ? `<canvas id="phPhoto" width="320" height="320" aria-label="Your photo, with the hair the tracker found tinted"></canvas><p class="hint">Tinted: the hair it found.</p>` : "") + `</div></div>`;
  }
  const AGE = {72: "adults", 16: "elders", 4: "teens", 2: "children", 1: "toddlers"};
  const agesSay = list => { const w = list.map(a => AGE[a]).filter(Boolean); return "for " + (w.length > 1 ? `${w.slice(0, -1).join(", ")} and ${w[w.length - 1]}` : w[0]); };

  // ---- reading the photo
  async function open(file) {
    const z = Z;
    Object.assign(z, {src: null, faces: [], pick: 0, cut: null, view: "", made: "", check: null, msg: "", note: "", reading: "Looking for a face"});
    K.draw();
    try {
      const bmp = await createImageBitmap(file), s = Math.min(1, 2400 / Math.max(bmp.width, bmp.height)), cv = document.createElement("canvas");
      cv.width = Math.round(bmp.width * s); cv.height = Math.round(bmp.height * s);
      cv.getContext("2d").drawImage(bmp, 0, 0, cv.width, cv.height); bmp.close?.();
      await Studio.sceneScripts();   // (2323: Make for the game is often opened without Scene)
      const faces = await StudioScene.findFaces(cv);
      if (z !== Z) return;
      z.src = cv; z.faces = faces; z.reading = "";
      if (!faces.length) { z.msg = K.errP("Couldn't find a face in it. A clear photo from the front works best."); return K.draw(); }
      await read();
    } catch (e) { if (z === Z) { z.reading = ""; z.msg = K.errP(couldnt("open the photo", e, "Try another.")); K.draw(); } }
  }
  const blank = () => Object.assign(document.createElement("canvas"), {width: SIDE, height: SIDE});
  // the square round the head: the photo, how surely each point is hair, and what each point is (1 face, 2 hair, 3 the rest of them, 0 behind, 9 outside the photo)
  async function read() {
    const z = Z, L = z.faces[z.pick].L, W = z.src.width, H = z.src.height, at = i => [L[i].x * W, L[i].y * H];
    z.reading = "Looking at the hair"; K.draw();
    const eyes = [at(468), at(473)], nose = at(1), mouth = [at(61), at(291)], mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
    const e = mid(...eyes), unit = Math.max(far(...eyes), far(e, mid(...mouth))), side = ROUND * unit, x0 = e[0] - side / 2, y0 = e[1] + .6 * unit - side / 2, k = SIDE / side;
    const cut = blank(), g = cut.getContext("2d", {willReadFrequently: true});
    g.fillStyle = "#808080"; g.fillRect(0, 0, SIDE, SIDE); g.imageSmoothingQuality = "high"; g.drawImage(z.src, -x0 * k, -y0 * k, W * k, H * k);
    const small = Object.assign(document.createElement("canvas"), {width: 256, height: 256}), sg = small.getContext("2d"); sg.imageSmoothingQuality = "high"; sg.drawImage(cut, 0, 0, 256, 256);
    const got = await (await StudioScene.kit.segModel()).segment(small), mk = got.categoryMask, cls = mk.getAsUint8Array().slice(), mw = mk.width, mh = mk.height;
    mk.close?.(); got.close?.();
    // (the finder's own points are 256 across: each kind is drawn up smoothly and the likeliest taken)
    const up = want => {
      const c = Object.assign(document.createElement("canvas"), {width: mw, height: mh}), cg = c.getContext("2d"), im = cg.createImageData(mw, mh);
      for (let i = 0; i < cls.length; i++) { const v = want(cls[i]) ? 255 : 0; im.data[4 * i] = im.data[4 * i + 1] = im.data[4 * i + 2] = v; im.data[4 * i + 3] = 255; }
      cg.putImageData(im, 0, 0);
      const b = blank(), bg = b.getContext("2d", {willReadFrequently: true}); bg.imageSmoothingQuality = "high"; bg.drawImage(c, 0, 0, SIDE, SIDE);
      return bg.getImageData(0, 0, SIDE, SIDE).data;
    };
    const hair = up(v => v === 1), face = up(v => v === 3), rest = up(v => v === 2 || v === 4 || v === 5);
    const oval = blank(), og = oval.getContext("2d", {willReadFrequently: true}); og.fillStyle = "#fff"; og.beginPath();
    OVAL.forEach((i, n) => { const p = at(i); og[n ? "lineTo" : "moveTo"]((p[0] - x0) * k, (p[1] - y0) * k); }); og.closePath(); og.fill();
    const ov = og.getImageData(0, 0, SIDE, SIDE).data, hp = blank(), hg = hp.getContext("2d"), hi = hg.createImageData(SIDE, SIDE), wp = blank(), wg = wp.getContext("2d"), wi = wg.createImageData(SIDE, SIDE);
    const lx = Math.max(0, Math.ceil(-x0 * k)), rx = Math.min(SIDE, Math.floor((W - x0) * k)), ty = Math.max(0, Math.ceil(-y0 * k)), by = Math.min(SIDE, Math.floor((H - y0) * k));
    let many = 0, top = 0;
    for (let y = 0; y < SIDE; y++) for (let x = 0; x < SIDE; x++) {
      const i = 4 * (y * SIDE + x), inside = x >= lx && x < rx && y >= ty && y < by, h = inside ? hair[i] : 0, back = 255 - h - face[i] - rest[i];
      let w = !inside ? 9 : h > 127 || (h >= face[i] && h >= rest[i] && h >= back) ? 2 : ov[i] > 127 || (face[i] >= rest[i] && face[i] >= back) ? 1 : rest[i] >= back ? 3 : 0;
      if (w === 2) { many++; if (ty > 0 && y < ty + 6) top++; }
      hi.data[i] = hi.data[i + 1] = hi.data[i + 2] = h; wi.data[i] = wi.data[i + 1] = wi.data[i + 2] = w; hi.data[i + 3] = wi.data[i + 3] = 255;
    }
    hg.putImageData(hi, 0, 0); wg.putImageData(wi, 0, 0);
    if (z !== Z) return;
    Object.assign(z, {cut, tint: hi, pics: {photo: cut, hair: hp, what: wp}, marks: [...eyes, nose, ...mouth].map(p => [(p[0] - x0) * k, (p[1] - y0) * k]), kind: "", up: false, sex: 0, share: null, made: "", view: "", check: null});
    if (z.marks.some(p => p.some(v => v < 0 || v > SIDE)) || many < 1500) { z.cut = null; z.msg = K.errP("Couldn't use this photo: there isn't enough hair in it to go by."); z.reading = ""; return K.draw(); }
    z.note = top > 60 ? "The top of the hair is outside the photo, so it may come out flat." : "";
    const guess = StudioScene.hairReading;
    try { const s = await guess.guessSex(z.src, L); if (z === Z && s) z.sex = s.sex === "m" ? 2 : 1; } catch (er) { console.warn("hair from a photo: the sex wasn't guessed:", er); }
    try { await kindOf(L); } catch (er) { console.warn("hair from a photo: its kind wasn't guessed:", er); }
    if (z !== Z) return;
    z.reading = ""; K.M.dirty = true;
    K.draw();
  }
  // what kind of hair it is, where Find online's picture model is on this PC: the photo against phrases, worked out once (hair_words.json, tools/hair_words.py)
  let wordsP = null;
  async function kindOf(L) {
    const z = Z, R = StudioScene.hairReading;
    const ready = await R.hairLooksReady();
    if (!ready?.model) return;
    const T = await (wordsP ||= fetch("/studio/hair_words.json").then(r => { if (!r.ok) throw new Error("its words aren't here"); return r.json(); }).catch(e => { wordsP = null; throw e; }));
    if (T.model !== ready.of) return;
    const W = z.src.width, H = z.src.height, P = L.slice(0, 468), xs = P.map(p => p.x * W), ys = P.map(p => p.y * H), fx = Math.min(...xs), fy = Math.min(...ys), fw = Math.max(...xs) - fx, fh = Math.max(...ys) - fy;
    const sum = new Array(768).fill(0);
    for (const [a, b, c, d] of [[-.7, -.9, 1.7, 1.5], [-.4, -.6, 1.4, .7]])
      (await R.sigEmbed(z.src, [Math.max(0, fx + a * fw), Math.max(0, fy + b * fh), Math.min(W, fx + c * fw), Math.min(H, fy + d * fh)], null)).forEach((v, i) => { sum[i] += v; });
    const len = Math.hypot(...sum), soft = (names, how) => { const s = names.map(n => T.words[n].reduce((t, v, i) => t + v * sum[i], 0) / len * how), m = Math.max(...s), e = s.map(v => Math.exp(v - m)), all = e.reduce((p, q) => p + q, 0); return e.map(v => v / all); };
    const names = KINDS.map(q => q[0]), share = soft(names, T.scale * .6), best = v => v.indexOf(Math.max(...v));
    let kind = names[best(share)];
    const up = soft(["up", "down"], T.scale)[0] > .6;
    if (up) kind = ["braids", "straight", "afro"][best(soft(["bun_braids", "bun_smooth", "bun_coils"], T.scale * .6))];
    else if (kind === "afro" && share[4] < .45) { const q = share.slice(); q[3] += q[4]; q[4] = 0; kind = names[best(q)]; }   // (coils that hang rather than stand)
    if (z !== Z) return;
    Object.assign(z, {kind, up, share: share.map(v => Math.round(v * 100) / 100)});
    const thin = soft(["bald", "buzz", "hairy"], T.scale);
    if (soft(["hat", "nohat"], T.scale)[0] > .75) z.note = "It looks like there's a hat or scarf in the photo, which would be made as hair.";
    else if (thin[0] + thin[1] > .5) z.note = "The hair looks thin or very short, which doesn't come out well.";
  }

  // ---- making it
  const b64 = cv => cv.toDataURL("image/png");
  async function make() {
    const z = Z;
    if (z.busy || z.job) return;
    z.busy = true; z.msg = ""; z.check = null; K.draw();
    const as = asked();
    let got;
    try {
      got = await K.api("/api/studio/photohair/start", {hood: K.M.hood, sex: z.sex, kind: z.kind, up: z.up, share: z.share, marks: z.marks.map(p => p.map(v => Math.round(v * 10) / 10)), processor: z.processor,
        photo: b64(z.pics.photo), hair: b64(z.pics.hair), what: b64(z.pics.what), ...(z.made && JSON.parse(z.madeAs)[0] === z.pick ? {again: z.made} : {})});
    } catch (e) { got = {error: couldnt("make the hair", e)}; }
    z.busy = false;
    if (got.error) z.msg = K.errP(got.error); else { z.job = got.job; z.madeAsNext = as; }
    if (z !== Z || !here()) return;   // (left meanwhile: it's shown on coming back)
    if (got.error) return K.draw();
    follow();
  }
  async function send(what) {
    const z = Z;
    if (z.busy || (what === "put" && !await K.askPut(K.M.hood, z.check))) return;
    z.busy = true; K.M.putting = what === "put"; z.msg = K.progHtml(null, what === "put" ? "Making it, checking it and saving it" : "Making it and checking it"); K.draw();
    let got;
    try { got = await K.api(`/api/studio/photohair/${what}`, {hood: K.M.hood, job: z.made, name: z.name}); }
    catch (e) { got = {error: couldnt(what === "put" ? "put it in the game" : "check it", e)}; }
    K.M.putting = false; z.busy = false;
    z.msg = got.error ? K.errP(got.error) : "";
    if (!got.error && what === "check") z.check = got;
    if (!got.error && what === "put") { K.M.made = null; K.M.dirty = false; z.msg = K.say(`Saved as “${got.file.replace(/\.package$/i, "")}”. Next time the game starts, it's in Create-a-Sim under ${got.colour} hair, marked with a star.${K.plainLine(got)}`); }
    if (z === Z && here()) { K.draw(); K.seeAnswer("#phPut"); }
  }
  async function ask(path, doing) {
    const z = Z;
    let got;
    try { got = await K.api(`/api/studio/photohair/${path}`, {}); } catch (e) { got = {error: couldnt(doing, e)}; }
    if (z !== Z || !here()) return;
    z.msg = got.error ? K.errP(got.error) : "";
    follow();
  }

  function paint() {
    const cv = $("#phPhoto");
    if (!cv || !Z?.cut) return;
    const g = cv.getContext("2d"), t = blank(), tg = t.getContext("2d"), im = tg.createImageData(SIDE, SIDE);
    for (let i = 0; i < im.data.length; i += 4) { im.data[i] = 60; im.data[i + 1] = 150; im.data[i + 2] = 235; im.data[i + 3] = Z.tint.data[i] * .45; }
    tg.putImageData(im, 0, 0);
    g.drawImage(Z.cut, 0, 0, cv.width, cv.height); g.drawImage(t, 0, 0, cv.width, cv.height);
  }
  function wire(box) {
    box.addEventListener("click", e => {
      const t = e.target.closest("button");
      if (!t || t.disabled) return;
      if (t.dataset.phSex) { if (Z.job || Z.busy) return; Z.sex = +t.dataset.phSex; K.M.dirty = true; return K.draw(); }
      if (t.id === "phGet") return ask("get", "start the download");
      if (t.id === "phStopGet") return ask("stopget", "stop it");
      if (t.id === "phRemove") return window.ask({title: "Remove the hair maker", html: "<p>Its download goes from this PC. Hair you've made and put in the game stays, and you can get the hair maker again.</p>", ok: "Remove it"}).then(y => y && ask("remove", "remove it"));
      if (t.id === "phMake") return make();
      if (t.id === "phStop") return ask("cancel", "stop it");
      if (t.id === "phCheck") return send("check");
      if (t.id === "phPut") return send("put");
    });
    box.addEventListener("input", e => { if (e.target.id === "phName") { Z.name = e.target.value; Z.check = null; K.M.dirty = true; } });
    box.addEventListener("change", e => {
      const t = e.target;
      if (t.id === "phFile" && t.files[0]) return open(t.files[0]);
      if (t.id === "phFace") { Z.pick = +t.value; Z.msg = ""; return read().catch(er => { Z.reading = ""; Z.msg = K.errP(couldnt("read the photo", er)); K.draw(); }); }
      if (t.id === "phKind") { Z.kind = t.value; Z.share = null; return K.draw(); }
      if (t.id === "phUp") { Z.up = t.checked; return K.draw(); }
      if (t.id === "phCpu") Z.processor = t.checked;
    });
  }
  window.StudioPhotoHair = {draw, get state() { return Z; }, get making() { return !!Z?.job; }, open, make};
})();
