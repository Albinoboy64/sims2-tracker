  // ---- (Phase 4b, 2c) Closer custom content online: Mod The Sims' newest hair, everyday clothes or glasses for the
  // photo Sim's sex (studio/online.py reads its listings at the pace it asks, on the player's click), each cover picture
  // compared with the item in the photo by SigLIP 2's picture half (Google, Apache 2.0) run here by ONNX Runtime Web, and
  // the closest shown for the player to choose from. Nothing is chosen for them: Add opens Add from Mod The Sims with
  // the page, and its checks, the gate and Undo. Measured on about 100 labelled previews (STAGE_LEDGER).
  // (1646) a photo that couldn't be used: said until the next one is taken, whichever of the two boxes it was for
  const photoWrong = m => toast(`Couldn't use that photo: ${m}`, true, 0, {one: "photo"});
  const photoRight = () => { for (const t of [...$("#toast").children]) if (t.dataset.one === "photo") t.remove(); };
  const ONLINE_KINDS = {hair: "hair", clothes: "clothes", glasses: "glasses and other accessories"};
  // where each kind sits round the face box (the face points' box, x0 y0 x1 y1 as parts of its width and height)
  const ONLINE_BOX = {hair: [-0.7, -0.9, 1.7, 1.5], glasses: [-0.2, 0.05, 1.2, 0.65], clothes: [-1.1, 1.15, 2.1, 3.6]};
  const ONLINE_SHOW = 10, TRY_COUNT = 3;
  // the other places the owner approved that aren't searched here, each with why (open in the browser); LeeFish, the
  // Internet Archive and Around the Sims 2 are, by Look in other places too (link-only: their downloads don't go
  // through Add from Mod The Sims)
  const ONLINE_ELSEWHERE = [
    ["SimFileShare", "https://simfileshare.net/", "a file host: links only, it has no listings"],
    ["Sims Graveyard", "https://www.simsgraveyard.com/", "links to creators' sites that have closed"],
    ["Garden of Shadows", "https://www.gardenofshadows.org.uk/", "open in your browser"],
    ["Sims 2 Artists", "https://sims2artists.com/", "open in your browser"],
    ["Medieval Sims", "https://www.medievalsims.com/", "open in your browser"],
    ["Sims Workshop", "https://www.simsworkshop.net/", "open in your browser"],
    ["Tumblr", "", "left out: too many posts link elsewhere or need a login"]];
  let sigP = null;
  const sigModel = () => (sigP ||= (async () => {
    const m = await fetch("/studio/online_means.json");
    if (!m.ok) throw new Error("the picture-matching model isn't here");
    return {...await ortModel("/api/studio/online/model"), means: await m.json()};
  })().catch(e => { sigP = null; throw e; }));
  // a picture (canvas or image) as SigLIP 2 takes it: padded square with grey (nothing cut off), 224 pixels, -1 to 1
  function sigInput(src, box = null) {
    const [x0, y0, x1, y1] = box || [0, 0, src.width, src.height], w = x1 - x0, h = y1 - y0, side = Math.max(w, h);
    const cv = document.createElement("canvas"); cv.width = cv.height = 224;
    const g = cv.getContext("2d", {willReadFrequently: true});
    g.fillStyle = "rgb(128,128,128)"; g.fillRect(0, 0, 224, 224);
    const k = 224 / side;
    g.imageSmoothingQuality = "high";
    g.drawImage(src, x0, y0, w, h, (side - w) / 2 * k, (side - h) / 2 * k, w * k, h * k);
    const px = g.getImageData(0, 0, 224, 224).data, out = new Float32Array(3 * 224 * 224);
    for (let i = 0; i < 224 * 224; i++) for (let c = 0; c < 3; c++) out[c * 224 * 224 + i] = px[i * 4 + c] / 127.5 - 1;
    return out;
  }
  async function sigEmbed(src, box, mean) {
    const v = Array.from(await (await sigModel()).run(sigInput(src, box), [1, 3, 224, 224]));
    let n = 0;
    for (const x of v) n += x * x;
    n = Math.sqrt(n) || 1;
    const c = v.map((x, i) => x / n - (mean?.[i] || 0));   // (centred: photos and game pictures sit apart in the model's space)
    let m = 0;
    for (const x of c) m += x * x;
    m = Math.sqrt(m) || 1;
    return c.map(x => x / m);
  }
  const onlineSeen = new Map();   // (each cover picture's numbers, made once a session)
  function onlineBox(ph, kind) {
    const W = ph.cv.width, H = ph.cv.height, P = ph.L.slice(0, 468), xs = P.map(p => p.x * W), ys = P.map(p => p.y * H);
    const fx = Math.min(...xs), fy = Math.min(...ys), fw = Math.max(...xs) - fx, fh = Math.max(...ys) - fy, [a, b, c, d] = ONLINE_BOX[kind];
    return [Math.max(0, fx + a * fw), Math.max(0, fy + b * fh), Math.min(W, fx + c * fw), Math.min(H, fy + d * fh)];
  }
  // shown in host (a part of the photo window its settings don't redraw), with Close
  function onlinePanel(host, ph, kind, win = {}) {   // (win.redraw: the photo window's settings and Sim again; win.hairPh: the photo hair is read from)
    const redraw = win.redraw || (() => {});
    const sex = ph.spec?.sex === "m" ? "m" : "f", st = {items: [], job: null, ranked: null, msg: "", busy: false, model: false, tr: null, tried: null, kept: new Set(), installed: new Set()};   // (installed: Mod The Sims numbers already in Downloads)
    const age = {Child: "c", Teen: "t", Elder: "e"}[ph.age] || "a";
    const mtsOnly = () => (st.ranked || []).filter(x => !x.site);   // (only Mod The Sims' can be tried on and added)
    const field_ = kind === "hair" ? ["style", "sname"] : ["outfit", "oname"];
    const before = {[field_[0]]: ph.spec[field_[0]], [field_[1]]: ph.spec[field_[1]], ...(kind === "clothes" ? {bottom: ph.spec.bottom, bname: ph.spec.bname} : {})};
    const putOn = x => { if (kind === "clothes") return wearFound(ph.spec, x.key, x.name, x.part); ph.spec.style = x.key; ph.spec.sname = x.name.slice(0, 120); };
    // (block B) the try ends with the panel: the earlier choice back unless one was kept, the holding folder emptied
    const unkept = () => (st.tried || []).some(x => x.key === ph.spec[field_[0]] && !st.kept.has(x.n) && !st.installed.has(x.n));   // (wearing one not installed)
    const endTry = (clear = true) => {   // (a new try empties the holding folder itself, so it sends no clear that could arrive after it)
      if (st.tr && unkept()) { Object.assign(ph.spec, before); redraw(); }
      if (st.tr && clear) api("/api/studio/online/try/clear", {}).catch(() => null);
      st.tr = null;
    };
    const bad = t => `<p class="hint sc-err" role="alert">${esc(t)}</p>`;
    host.hidden = false;
    host.innerHTML = `<div class="sc-dlg-head"><h4>Find ${ONLINE_KINDS[kind]} online</h4><button type="button" class="x" id="scOnClose" aria-label="Close">×</button></div><div id="scOnBody"></div><div id="scOnAdd"></div>`;
    PH.onlineEnd?.(); PH.onlineEnd = () => endTry(); PH.onlineUnkept = unkept;
    host.querySelector("#scOnClose").onclick = () => { endTry(); PH.onlineEnd = PH.onlineUnkept = null; host.hidden = true; host.innerHTML = ""; };
    {
      const body = host.querySelector("#scOnBody");
      let timer = 0, ranking = 0;
      const load = async () => {
        const got = await api(`/api/studio/online/find?kind=${kind}&sex=${sex}&age=${age}&hood=${encodeURIComponent(S.scene.hood)}`);
        st.installed = new Set(got.installed || []); st.items = got.items || []; st.job = got.job; st.model = got.model; st.mjob = got.model_job; st.mb = got.model_mb;
        if (st.job?.state === "running" || st.mjob?.state === "running") { clearTimeout(timer); timer = setTimeout(() => body.isConnected && load().then(draw), 1500); }
        else if (st.items.length && st.model && !st.ranked) rank();
      };
      const rank = async () => {
        const run = ++ranking;
        try {
          const {means} = await sigModel();
          st.msg = progHtml(null, "Comparing the pictures with the photo"); draw();
          const want = await sigEmbed(ph.cv, onlineBox(ph, kind), means.photo);
          const out = [];
          for (const [i, it] of st.items.entries()) {
            if (run !== ranking || !body.isConnected) return;
            let e = onlineSeen.get(it.pic);
            if (!e) {
              const img = new Image(); img.src = `/api/studio/online/picture?name=${encodeURIComponent(it.pic)}`;
              try { await img.decode(); } catch { continue; }
              e = await sigEmbed(img, null, means.preview); onlineSeen.set(it.pic, e);
            }
            out.push({...it, score: e.reduce((t, x, k) => t + x * want[k], 0)});
            if (i % 5 === 4) { st.msg = progHtml(100 * (i + 1) / st.items.length, "Comparing the pictures with the photo"); draw(); }
          }
          st.ranked = out.sort((a, b) => b.score - a.score); st.msg = "";
        } catch (er) { st.msg = bad(couldnt("compare the pictures", er)); }
        draw();
      };
      const draw = () => {
        if (!body.isConnected) return;
        const j = st.job, run = j?.state === "running";
        let h = hintMore(st.items.some(x => x.site) ? `The newest ${ONLINE_KINDS[kind]} from Mod The Sims and other places, the closest to the photo first.`
          : `Mod The Sims' newest ${ONLINE_KINDS[kind]}, the closest to the photo first.`,
          "The tracker reads Mod The Sims' Sims 2 listings only when you press Look on Mod The Sims, at the pace the site asks for (a page every 30 seconds), "
          + "and keeps them for a week. Each cover picture is compared with the photo on this PC. Nothing is added to the game unless you choose an item and install it. "
          + `Look in other places too reads LeeFish and the Internet Archive${kind === "clothes" ? ", and Around the Sims 2's clothes for their age" : ""}, each at its own pace: `
          + "those open in your browser, as their downloads can't be checked and added here.")
          + `<details class="sc-more"><summary>Other places, not searched here</summary><ul>${ONLINE_ELSEWHERE.map(([n, u, w]) => `<li>${u ? `<a href="${u}" target="_blank" rel="noopener noreferrer">${n}</a>` : n}: ${w}.</li>`).join("")}</ul></details>`;
        if (!st.model) {
          const mrun = st.mjob?.state === "running";
          h += `<p class="hint">Comparing pictures needs a picture-matching model on this PC (${st.mb || 107} MB, downloaded once from the tracker's GitHub page).</p>`
            + `<div class="sc-tools"><button type="button" class="btn small" id="scOnModel"${mrun ? " disabled" : ""}>Get the model</button></div>`
            + (mrun ? progOfHtml(st.mjob.progress, "Downloading the picture-matching model", true) : "")
            + (st.mjob?.state === "error" ? bad(st.mjob.error) : "");
        }
        h += `<div class="sc-tools"><button type="button" class="btn small" id="scOnRead"${run ? " disabled" : ""}>${st.items.some(x => !x.site) ? "Look for newer ones" : "Look on Mod The Sims"}</button>`
          + `<button type="button" class="btn small" id="scOnElse"${run ? " disabled" : ""} title="${kind === "clothes" ? "LeeFish, the Internet Archive and Around the Sims 2" : "LeeFish and the Internet Archive"}: links only">Look in other places too</button>`
          + (run ? `<button type="button" class="btn small" id="scOnStop">Stop</button>` : "") + `</div>`;
        if (run) h += progOfHtml(j.progress, j.text || "Working", true);
        if (j?.state === "error") h += bad(j.error);
        if (j?.state === "done" && j.notes?.length) h += `<p class="hint">${esc(j.notes.join(" "))}</p>`;
        const list = st.ranked || (st.model ? [] : st.items);
        if (list.length) {
          h += `<ul class="sc-onlist">${list.slice(0, ONLINE_SHOW).map(it => `<li><img src="/api/studio/online/picture?name=${esc(it.pic)}" alt="" loading="lazy">`
            + `<span><a href="${esc(it.page)}" target="_blank" rel="noopener noreferrer">${esc(it.title || (it.site ? "An item" : "Mod The Sims item"))}</a>${it.site ? `<br><span class="hint">${esc(it.site)}</span>` : ""}</span>`
            + (it.site ? `<span></span>` : st.installed.has(it.n) ? `<span class="hint">Installed</span>` : `<button type="button" class="btn small" data-on-add="${esc(it.page)}" title="Reads its page, then checks it before anything goes in">Add</button>`) + `</li>`).join("")}</ul>`;
        } else if (!run && !st.items.length) h += `<p class="hint">Nothing read yet.</p>`;
        if (mtsOnly().length && kind !== "glasses") h += tryHtml();
        body.innerHTML = h + `<div aria-live="polite">${st.msg}</div>`;
      };
      // ---- (block B) the closest few tried on: downloaded into a holding folder, checked, drawn on the Sim from a
      // trial index and ranked by the same closest-hairstyle and closest-outfit searches as the game's own
      const tryHtml = () => {
        const j = st.tr;
        let h = `<h4>Try them on</h4>`;
        const n = Math.min(TRY_COUNT, mtsOnly().length);
        if (!j || j.state === "idle") return h + `<p class="hint">Gets the closest ${n} from Mod The Sims into a holding folder (not the game), checks them and puts each on them here.</p>`
          + `<div class="sc-tools"><button type="button" class="btn small" id="scOnTry">Try the closest ${n} on them</button></div>`;
        if (j.state === "running") return h + progOfHtml(j.progress, j.text || "Working", true);
        if (j.state === "error") return h + bad(j.error) + `<div class="sc-tools"><button type="button" class="btn small" id="scOnTry">Try again</button></div>`;
        const out = (j.items || []).map(it => {
          const best = (st.tried || []).filter(x => x.n === it.n).sort((a, b) => b.score - a.score)[0];
          const why = !it.packages.length ? (it.damaged.length ? "Left out: the check found damage." : "Nothing in it could be tried on.")
            : !best && st.tried && st.meshless?.[it.n] && !st.keyed?.has(it.n) ? "Needs another download for its 3D shape (mesh). Its page says which."
            : !best && st.tried && kind === "clothes" ? "No everyday clothes for this Sim's age and sex in it."
            : !best ? (st.tried ? "Not a style for this Sim's age or sex." : "Reading it…") : best.score < 0 ? "Not compared" : `${Math.round(best.score * 100)}% alike on them`;
          const on = best && ph.spec[field_[0]] === best.key;
          return `<li><span><a href="${esc(it.page)}" target="_blank" rel="noopener noreferrer">${esc(it.title)}</a><br><span class="hint">${esc(why)}</span></span>`
            + (best ? `<button type="button" class="btn small${on ? " on" : ""}" data-on-wear="${esc(best.key)}" aria-pressed="${on}">Wear</button>` : "<span></span>")
            + (best ? (st.kept.has(it.n) ? `<span class="hint">Kept</span>` : st.installed.has(it.n) ? `<span class="hint">Installed</span>` : `<button type="button" class="btn small" data-on-keep="${esc(it.page)}" data-on-n="${it.n}" title="Installs it the usual way, with its checks and Undo">Keep</button>`) : "") + `</li>`;
        });
        return h + `<ul class="sc-ontry">${out.join("")}</ul><p class="hint">Closing this puts back what they wore unless you keep one; the rest are deleted.</p>`;
      };
      const tryPoll = async () => {
        let got;
        try { got = await api(`/api/studio/online/try?hood=${encodeURIComponent(S.scene.hood)}`); } catch (er) { st.msg = bad(couldnt("follow the download", er)); return draw(); }
        st.tr = got.job; st.meshless = got.meshless || {}; st.installed = new Set(got.installed || []); st.keyed = new Set(Object.values(got.keys || {}).map(v => v[1]));
        if (got.job.state === "running") { setTimeout(() => body.isConnected && tryPoll(), 1500); return draw(); }
        if (got.job.state === "ready" && !st.tried) {
          draw();
          try {
            const keys = got.keys || {}, q = "&trial=1", say = p => { st.msg = progHtml(p, "Comparing them on the Sim"); draw(); };
            let list;
            if (kind === "hair") { ph.hairAge = ph.age || "Adult"; list = await closestHair(win.hairPh?.() || ph, await headMap(ph.spec.sex, ph.hairAge), say, q); }
            else list = await closestOutfits(ph, say, q);
            st.tried = list.filter(x => keys[x[0]]).map(x => ({key: x[0], name: x[1], score: x[3], part: x[4], n: keys[x[0]][1]}));
            st.msg = "";
          } catch (er) {   // (not compared with the photo: still there to wear, in the listing's order)
            st.msg = `<p class="hint">Couldn't compare them with the photo: ${stopped(esc(why(er)))} Wear each to see.</p>`;
            const keys = got.keys || {}, fits = [];
            if (kind === "clothes") try {   // (the outfits a Sim of this age and sex can wear, as the comparison would have had them)
              for (let from = 0, total = 1; from < total; from += 25) {
                const page = await api(`/api/studio/photo/outfits.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(ph.age || "Adult")}&sex=${ph.spec.sex}&from=${from}&n=25&trial=1`);
                wearLabels(page); total = page.total || 0; fits.push(...(page.items || []));
                if (!(page.items || []).length) break;
              }
            } catch { fits.length = 0; }
            st.tried = fits.filter(x => keys[x[0]]).map(x => ({key: x[0], name: x[1], score: -1, part: x[4], n: keys[x[0]][1]}));
          }
        }
        draw();
      };
      body.addEventListener("click", async e => {
        if (e.target.closest("#scOnTry")) {
          if (st.starting) return;   // (pressed twice: it would be asked after twice)
          st.starting = true;
          endTry(false); st.tried = null;
          try { const got = await api("/api/studio/online/try", {kind, numbers: mtsOnly().slice(0, TRY_COUNT).map(x => x.n), who: ({Child: "c", Teen: "t", Elder: "e"}[ph.age] || "a") + sex}); if (got.error) { st.msg = bad(got.error); return draw(); } st.tr = got.job; }
          catch (er) { st.msg = bad(couldnt("start", er)); return draw(); }
          finally { st.starting = false; }
          return tryPoll();
        }
        const wear = e.target.closest("[data-on-wear]");
        if (wear) {
          const x = st.tried.find(t => t.key === wear.dataset.onWear);
          putOn(x);
          redraw(); return draw();
        }
        const keep = e.target.closest("[data-on-keep]");
        if (keep) {
          const add = host.querySelector("#scOnAdd");
          const best = st.tried.filter(x => x.n === +keep.dataset.onN).sort((a, b) => b.score - a.score)[0];
          mtsPanel(add, keep.dataset.onKeep, () => {   // (installed: worn, and staying when the try ends)
            st.kept.add(best.n); putOn(best); redraw(); draw();
          });
          return add.scrollIntoView?.({block: "nearest"});
        }
        if (e.target.closest("#scOnRead") || e.target.closest("#scOnElse")) {
          const places = !!e.target.closest("#scOnElse");
          try { const got = await api("/api/studio/online/find", places ? {kind, sex, places, age} : {kind, sex}); if (got.error) { st.msg = bad(got.error); return draw(); } st.ranked = null; ranking++; st.msg = ""; }   // (a ranking under way stops: it'd miss the new ones)
          catch (er) { st.msg = bad(couldnt("start", er)); return draw(); }
          await load(); draw();
        } else if (e.target.closest("#scOnModel")) {
          try { const got = await api("/api/studio/online/model/get", {}); if (got.error) { st.msg = bad(got.error); return draw(); } }
          catch (er) { st.msg = bad(couldnt("start the download", er)); return draw(); }
          st.msg = ""; await load(); draw();
        } else if (e.target.closest("#scOnStop")) { await api("/api/studio/online/stop", {}).catch(() => null); await load(); draw(); }
        else { const b = e.target.closest("[data-on-add]"); if (b) { mtsPanel(host.querySelector("#scOnAdd"), b.dataset.onAdd); host.querySelector("#scOnAdd").scrollIntoView?.({block: "nearest"}); } }
      });
      body.innerHTML = progHtml(null, "Looking at what's been read");
      load().then(draw, er => { st.msg = bad(couldnt("load", er)); draw(); });
    }
  }
  // (Make for the game, stage 1: studio/web/maker.js) the one screen for colours made for the game, over Scene; a
  // photo Sim's hairstyle or clothes start it in the photo's own colour (the 0.77 recolour dialog moved in there)
  function maker(start = null, onMade = null) {
    window.Studio?.maker?.({hood: S.scene?.hood || current, ...(start ? {start} : {}), ...(onMade ? {onMade} : {})});
  }
  function photoDialog(edit = null, made = false, copy = null) {   // (N1) made: a New Sim with no photo, edit what they start from (scene/new_sim.js)
    const ph = {run: 0, sexTouched: !!edit, accOn: PH.accOn ?? (edit ? !!Object.keys(edit.acc || {}).length : undefined), sims: PH.simsStyle ?? !!edit?.sims, age: edit?.age || "Adult", spec: edit ? {...edit, fit: {...edit.fit}} : null, L: null, cv: null, strength: edit?.strength || 1.5, raw: null, id: edit?.id || null, n: 0, more: [], moreN: 0, unread: [...(edit?.photos || [])]};   // (1.5, the default: the photo as it is (0.62: fitNow draws and adjusts until the Sim matches); first, because the face model sees only about half a face's shape)
    if (ph.id) { ph.saved = photoKey(ph); ph.savedPick = edit.pick || 0; lowSeed(ph.id, ph.spec); }   // (8.38: as opened; 1451: and a bottom that was found is still one)
    ph.keep = ph.savedKeep = edit ? !!edit.photo : store.get("scPhKeep", true);   // (8.41: kept unless the player unticks it, which is remembered)
    PH.open = ph;   // (the bench reads the whole fit from here: the dialog shows one slider group, in steps of 5)
    ph.byShape = !!store.get("scPhByShape", false);   // (P1)
    ph.goGame = !!PH.goGame; PH.goGame = false;
    // (Part 7) the steps across the top, each a button to its part; the current one marked
    const bare = made || !!edit && !fromPhoto({spec: edit});   // (N1: no photo with them, so their sex, age and starting face here instead, in Change too)
    const STEPS = [bare ? ["photo", "Start"] : ["photo", "Photo"], ["face", "Face"], ["wear", "Hair and clothes"], ["save", "Save"], ["game", "In the game"]];
    if (made) { ph.copy = copy; newSimStart(ph); }
    dialog(made ? "New Sim" : edit ? `Change ${esc(edit.name)}` : "New Sim from a photo",
      `<ol class="sc-steps" id="scPhSteps" aria-label="Steps">${STEPS.map(([k, t], n) => `<li><button type="button" class="sc-step" data-ph-step="${k}"><b>${n + 1}</b> ${t}</button></li>`).join("")}</ol>`
      + `<div class="sc-ph2"><div class="sc-ph2-photos">`
      + (edit ? "" : `<div class="sc-tools"><button type="button" class="btn small primary" id="scPhFile">Choose a photo…</button>`
        + field("Sex", `<select id="scPhSex"><option value="f">Female</option><option value="m">Male</option></select>`)
        + field("Age", `<select id="scPhAge" title="The age the photo shows">${PHOTO_AGES.map(a => `<option${a === "Adult" ? " selected" : ""}>${a}</option>`).join("")}</select>`) + `</div>`
        + `<input type="file" id="scPhIn" accept="image/png, image/jpeg, image/webp, .jpg, .jpeg, .png, .webp, .heic, .heif" hidden>`)
      + (bare ? newSimHtml(ph) : "") + (edit && !made ? `<div id="scPhAgain"${edit.photo ? " hidden" : ""}><button type="button" class="btn small" id="scPhAgainGo">Add a photo of them…</button><p class="hint">${bare ? "" : "No photo is kept with them. "}Adding one leaves their face as it is${edit.photos?.length ? `, and brings back the ${edit.photos.length === 1 ? "one from another angle" : `${edit.photos.length} from other angles`}` : ""}.</p><input type="file" id="scPhAgainIn" accept="image/png, image/jpeg, image/webp, .jpg, .jpeg, .png, .webp" hidden></div>` : "")
      + `<div class="sc-phbox" id="scPhPhotoBox"${edit ? " hidden" : ""}><canvas id="scPhPhoto" aria-label="The photo"></canvas><p class="sc-phempty">Your photo shows here<small>A clear photo, face on, works best. Or drop one here. A second one from the side helps a lot.</small></p></div>`
      + `<div id="scPhMore"></div>`
      + `<label class="sc-check" id="scPhKeepRow"${edit?.photo ? "" : " hidden"}><input type="checkbox" id="scPhKeep"${(edit ? edit.photo : store.get("scPhKeep", true)) ? " checked" : ""}> Keep the photos with them, to change them from these later</label>`
      + (edit ? "" : `<p class="hint">The photos stay on this PC.<span id="scPhKeepSay" hidden> Untick it to keep only the face's slider amounts and colours.</span></p>`)
      + `</div><div class="sc-ph2-view">`
      + `<div class="sc-phbox sc-ph3dbox" id="scPhSimBox"><canvas id="scPh3d" tabindex="0" aria-label="Their Sim: drag, or use the arrow keys, to turn them"></canvas><canvas id="scPhSim" hidden></canvas>`
      + `<p class="sc-phempty">Their Sim shows here<small>It's made from the photo in a few seconds.</small></p><div class="sc-ph3dwait" id="scPhWait" role="status" hidden></div></div>`
      + `<div class="sc-ph3dbar"><div class="sc-seg" role="group" aria-label="View">${[["face", "Face"], ["body", "Whole body"]].map(([k, t]) => `<button type="button" class="chip-btn${k === (PH.view3 || "face") ? " on" : ""}" data-ph-view="${k}" aria-pressed="${k === (PH.view3 || "face")}">${t}</button>`).join("")}</div>`
      + `<span class="sc-ph3dturn"><button type="button" class="btn small" data-ph-turn="-1" title="Turn them to their right">Turn left</button><button type="button" class="btn small" data-ph-turn="0" title="Face on again">Face on</button><button type="button" class="btn small" data-ph-turn="1" title="Turn them to their left">Turn right</button></span></div>`
      + `<p class="hint">Drag the Sim to turn them all the way round.</p>`
      + `</div><div class="sc-ph2-set"><div class="hint" id="scPhProg" aria-live="polite"></div><div class="hint" id="scPhLook" role="status" hidden></div><div id="scPhSet"></div><div id="scPhOnline" class="sc-onpanel" hidden></div></div></div>`, box => {
      box.classList.add("sc-phdlg"); box.classList.toggle("sc-newsim", bare);
      const prog = box.querySelector("#scPhProg"), set = box.querySelector("#scPhSet"), simCv = box.querySelector("#scPhSim");
      // (Part 7) an empty box says what will show in it, until something is drawn there (its width set)
      for (const cv of box.querySelectorAll(".sc-phbox canvas")) new MutationObserver(() => cv.parentElement.classList.add("has")).observe(cv, {attributes: true, attributeFilter: ["width", "height"]});
      if (edit) box.querySelector("#scPhSimBox").classList.add("has");
      const stepNow = () => !ph.spec ? "photo" : !ph.id ? (ph.spec.style || ph.spec.outfit ? "wear" : "face") : photoUnsaved(ph) ? "save" : "game";
      const steps = () => {
        const on = stepNow(), at = STEPS.findIndex(x => x[0] === on);
        box.querySelectorAll("[data-ph-step]").forEach((b, n) => { b.classList.toggle("on", n === at); b.classList.toggle("done", n < at); b.disabled = n > 0 && !ph.spec; if (n === at) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current"); });
      };
      steps();
      box.querySelector("#scPhKeep").addEventListener("change", e => {
        ph.keep = e.target.checked;
        if (!edit) store.set("scPhKeep", ph.keep);
        mainBtn(); steps();
      });
      box.querySelector("#scPhSteps").addEventListener("click", e => {
        const k = e.target.closest("[data-ph-step]")?.dataset.phStep;
        if ((k === "face" || k === "wear") && ph.spec && ph.tab !== k) { ph.tab = k; settings(); }   // (13 Dec 2026: its tab opened)
        const to = {photo: bare ? "#scNwBox:not([hidden]), #scPhSimBox" : "#scPhPhotoBox:not([hidden]), #scPhSimBox", face: "[data-ph-grp], #scPhName", wear: "#scPhStyle", save: "#scPhSave", game: ".sc-phgame, #scPhSave"}[k];
        const el = to && box.querySelector(to);
        if (el) { el.scrollIntoView({block: "nearest", behavior: smooth()}); (el.matches("button, select, input") ? el : el.querySelector("button, select, input"))?.focus({preventScroll: true}); }
      });
      // (8.38) their Sim drawn again after a change: one drawing at a time, and changes made meanwhile are drawn once it's
      // done (each used to be asked for in full, one behind the other). A bar over the Sim when it takes a moment.
      const waitBox = box.querySelector("#scPhWait"), wait3 = (pct, text) => { waitBox.hidden = false; waitBox.innerHTML = progHtml(pct, text); };
      let drawing = null, drawAgain = false;
      const show = () => {
        ph.n++;
        if (drawing) { drawAgain = true; return drawing; }
        return drawing = (async () => {
          try { do { drawAgain = false; await drawOnce(); } while (drawAgain && box.isConnected); }
          finally { drawing = null; waitBox.hidden = true; }
        })();
      };
      const drawOnce = async () => {
        const occ = ph.occ || "", ask = `hood=${encodeURIComponent(S.scene.hood)}&age=${ph.age}${occ ? `&outfit=${occ}` : ""}&spec=${encodeURIComponent(JSON.stringify(ph.spec))}`, style = ph.spec.style;
        try {
          await face3dReady(() => box.isConnected, s => wait3(s.progress?.pct ?? null, "Reading the game's 3D files"));
          const got = await whileDrawing(api(`/api/studio/photo/face.json?lists=0&${ask}`), (pct, text) => { if (box.isConnected) wait3(pct, text || "Drawing their Sim"); });
          if (got?.error || !got?.face) throw new Error(got?.error || "the tracker didn't send it");
          if (!box.isConnected) return;
          if (style) { (ph.styleCant ??= {})[style] = got.hair_cant; cantSay(); }
          if (occ) { ph.bodyOcc = got.face.body || null; occNames(ph); } else ph.body = got.face.body || null;   // (O2: the top and bottom they're drawn in; N3: and for the occasion shown)
          const say = box.querySelector("#scPhWornFor");
          if (say) { say.textContent = wornForSay(ph); say.hidden = !say.textContent; }
          if (box.querySelector("#scPhGameBox")) redoBox("scPhGameBox");   // (1125: it says what these clothes do in the game)
          await view3(got);
          if (/^Couldn't draw their Sim/.test(prog.textContent)) prog.textContent = "";
          if (PH.flat && !drawAgain) await flatPicture(ask);
        } catch (e) { if (box.isConnected && e.message) prog.textContent = couldnt("draw their Sim", errWhy(e, "draw that Sim")); }
      };
      const flatPicture = async ask => {   // (the bench's: the fitted face front on, as the likeness is measured)
        const got = await api(`/api/studio/photo/face.json?view=face&${ask}`);
        if (got?.error) throw new Error(got.error);
        const map = await headMap(ph.spec.sex, ph.age).catch(() => null) || {opts: {}};
        const h = await drawHead(got.face, 360, {...map.opts, hair: true, asSeen: true});   // (0.72c: not the mirror image)
        simCv.width = simCv.height = 360; simCv.getContext("2d").drawImage(h.cv, 0, 0);
      };
      // (13 Dec 2026) their Sim in 3D beside the photos: the whole Sim in their clothes, framed on the face or the whole
      // body, turned all the way round by dragging, the arrow keys or the buttons. Made again for each change (its
      // framing is set when it's made); one drawing context, given back when the window closes.
      let cv3 = box.querySelector("#scPh3d");
      const host3 = box.querySelector("#scPhSimBox");
      ph.yaw = 0;
      const paint3 = () => {
        const v = PH.dlgView;
        if (!v) return;
        const [lo, hi] = v.range || [0, 1.8], face = (PH.view3 || "face") === "face";
        v.draw(ph.yaw, face ? 0.05 : 0.08, face ? 5 : 1, face ? hi - 0.11 - (lo + hi) / 2 : 0);   // (face: the head and neck fill the view)
      };
      const cv3Handlers = [];
      const view3 = got => new Promise(shown => {
        // (a closed view loses its canvas's picture for good, so each Sim drawn gets a new canvas, keeping its handlers;
        // 8.38: it takes the old one's place once its textures are in, so the Sim never blinks out)
        const fresh = cv3.cloneNode(false), r = host3.getBoundingClientRect(), w = Math.max(240, Math.round(r.width)), h = Math.max(300, Math.round(r.height)), dpr = devicePixelRatio || 1;
        for (const [k, f] of cv3Handlers) fresh.addEventListener(k, f);
        let v = null, late = 0, first = true;
        const slow = setTimeout(() => wait3(null, "Loading their textures"), 350);
        const swap = () => {
          if (!v) return;
          if (!first) { if (PH.dlgView === v) paint3(); return; }
          first = false; clearTimeout(late); clearTimeout(slow);
          if (!box.isConnected) { v.close(); return shown(); }
          const focus = document.activeElement === cv3;
          PH.dlgView?.close?.(); PH.dlgView = v;
          cv3.replaceWith(fresh); cv3 = fresh; if (focus) fresh.focus({preventScroll: true});
          fresh.style.width = w + "px"; fresh.style.height = h + "px";
          try { const sk = M.skeleton(got.face.studio); v.poseActor(0, M.bonesOf(sk, M.world(sk))); } catch {}
          host3.classList.add("has");
          paint3();
          shown();
        };
        v = S3View(fresh, [tintedFace(ph, got.face)], {size: [w * dpr | 0, h * dpr | 0], places: [{x: 0, y: 0, turn: 0}], shadows: () => true, onReady: () => setTimeout(swap)});
        if (!v) { clearTimeout(slow); prog.textContent = "Couldn't draw their Sim: this window can't show 3D. Close other 3D windows, then try again."; return shown(); }
        late = setTimeout(swap, 8000);   // (a texture that never comes doesn't keep the Sim away)
      });
      const setView = k => {
        PH.view3 = k;
        box.querySelectorAll("[data-ph-view]").forEach(x => { const on = x.dataset.phView === k; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on); });
      };
      {
        let drag = null;
        const up = () => { drag = null; };
        cv3Handlers.push(["pointerdown", e => { drag = {x: e.clientX, yaw: ph.yaw}; cv3.setPointerCapture(e.pointerId); }],
          ["pointermove", e => { if (!drag) return; ph.yaw = drag.yaw + (e.clientX - drag.x) * 0.012; paint3(); }],
          ["pointerup", up], ["pointercancel", up],
          ["keydown", e => {
            const d = {ArrowLeft: -1, ArrowRight: 1}[e.key];
            if (d) { e.preventDefault(); ph.yaw += d * Math.PI / 12; paint3(); } else if (e.key === "Home") { e.preventDefault(); ph.yaw = 0; paint3(); }
          }]);
        for (const [k, f] of cv3Handlers) cv3.addEventListener(k, f);
        box.querySelector(".sc-ph3dbar").addEventListener("click", e => {
          const b = e.target.closest("button");
          if (!b) return;
          if (b.dataset.phView) setView(b.dataset.phView);
          else if (b.dataset.phTurn) { const d = +b.dataset.phTurn; ph.yaw = d ? ph.yaw + d * Math.PI / 4 : 0; }
          paint3();
        });
      }
      let showT = 0;
      const later = () => { clearTimeout(showT); showT = setTimeout(show, 250); };
      // (0.48) their hairstyle: the game's choice, or one of the closest to the photo (once looked for)
      const outfitHtml = sp => {   // (0.50) their clothes: the game's choice, or one of the closest to the photo
        if (ph.occ) return occHtml(ph);   // (N3)
        const list = [...(ph.outfits || [])];
        if (sp.outfit && !list.some(x => x[0] === sp.outfit)) list.unshift([sp.outfit, sp.oname || "Chosen before", "", -1]);
        return `<div id="scPhClothesBox">${occPick(ph)}<div class="sc-mvrow">` + field("Clothes", `<select id="scPhOutfit"><option value="">The game's choice</option>`
            + list.map(([k, nm, file, sc]) => `<option value="${esc(k)}"${k === sp.outfit ? " selected" : ""}>${esc(wearName(nm))}${file ? " (Downloads)" : ""}${sc >= 0 ? `: ${Math.round(sc * 100)}% alike` : ""}</option>`).join("") + `</select>`)
          + (ph.L ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhOutfitFind"${ph.finding ? " disabled" : ""}>${ph.outfits ? "Look again" : "Find the closest to the photo"}</button>`
             + (PHOTO_ONLINE ? `<button type="button" class="btn small" data-ph-online="clothes" title="Mod The Sims' newest clothes, closest to the photo first">Find online…</button>` : "")
             + (sp.outfit && ph.src && ph.tint?.worn !== tintWorn(ph) ? `<button type="button" class="btn small" id="scPhTintOpen" title="See them in the photo's colours, then make them">In the photo's colours…</button>` : "") + `</div>` : "")
          + shapeHtml(ph) + tintHtml(ph)   // (P1)
          // (O2) any installed top, bottom or full outfit, from the lists Try on… has
          + `<div class="sc-tools"><button type="button" class="btn small" id="scPhWardOpen" title="Any installed clothes, custom content too">Choose a top, bottom or outfit…</button></div>`
          // (0.72, B6) the game's three body shapes: fit and fat change the bare skin, and fat the clothes too
          + (photoFitAge(ph) !== "Child" ? field("Body", `<select id="scPhBody" title="Their build, as the game's fitness and weight show it">${[["", "Normal"], ["fit", "Fit"], ["fat", "Fat"]].map(([k, t]) => `<option value="${k}"${k === (sp.body || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`) : "")
          + `</div>` + (sp.outfit && sp.bottom ? `<p class="hint" id="scPhWornWith">Worn with ${esc(wearName(sp.bname || "a bottom"))}, ${LOW_FOUND.get(sp) === sp.bottom ? "the closest to the photo" : "which you chose"}.</p>` : "")
            + `<p class="hint" id="scPhWornFor"${wornForSay(ph) ? "" : " hidden"}>${esc(wornForSay(ph))}</p></div>`;
      };
      // (2272) whether Put in the game can't write their hairstyle yet: as the list says, or for one kept from before the drawing of them (2287)
      const styleCant = sp => { const c = (ph.styles || []).flatMap(x => x[4] || []).find(c => c[0] === sp.style); return !!sp.style && !!(c ? c[6] : ph.styleCant?.[sp.style]); };
      const cantLook = sp => styleCant(sp) ? "" : (ph.styles || []).some(x => (x[4] || []).some(c => c[6])) || Object.values(ph.styleCant || {}).some(Boolean) ? ' style="visibility:hidden"' : " hidden";   // (2293: its room is kept while a style listed would need it, so the menu stays where it is)
      const cantSay = () => { const p = set.querySelector("#scPhStyleCant"), look = cantLook(ph.spec); if (p) { p.hidden = look === " hidden"; p.style.visibility = look && !p.hidden ? "hidden" : ""; } };   // (2286: at once, while the menu is still in use)
      const hairStyleHtml = sp => {
        const list = [...(ph.styles || [])];
        if (sp.style && !list.some(x => x[0] === sp.style)) list.unshift([sp.style, sp.sname || "Chosen before", "", -1]);
        if (PH.hairNeeds?.model_job?.state === "running") setTimeout(() => { if (box.isConnected) hairModelWatch(() => box.isConnected, () => redoBox("scPhHairBox")); });
        const more = (list.find(x => x[0] === sp.style)?.[4] || []).filter(c => c[2] && c[0] !== sp.style).slice(0, 30);   // (2203: a style has one place, so its other colours in Downloads are listed for the one they wear)
        return `<div id="scPhHairBox"><div class="sc-mvrow">` + field("Hairstyle", `<select id="scPhStyle"><option value="">The game's choice</option>`
            + list.map(([k, nm, file, sc, , look]) => `<option value="${esc(k)}"${k === sp.style ? " selected" : ""}>${esc(wearName(nm))}${file ? " (Downloads)" : ""}${sc >= 0 && !look ? `: ${Math.round(sc * 100)}% alike` : ""}</option>`).join("")
            + (more.length ? `<optgroup label="The same style from Downloads">${more.map(([k, nm]) => `<option value="${esc(k)}">${esc(wearName(nm))}</option>`).join("")}</optgroup>` : "") + `</select>`)
          + (ph.L ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhStyleFind"${ph.finding ? " disabled" : ""}>${ph.styles ? "Look again" : "Find the closest to the photo"}</button>`
             + (PHOTO_ONLINE ? `<button type="button" class="btn small" data-ph-online="hair" title="Mod The Sims' newest hairstyles, closest to the photo first">Find online…</button>` : "") + `</div>` : "")
          + `</div><p class="hint" id="scPhStyleCant"${cantLook(sp)}>The tracker can't put this hairstyle in the game yet, so they'd wear another there.</p>${ph.L && ph.styles ? hairModelHtml() : ""}</div>`;
      };
      // (0.70c) Glasses and jewellery: a tick box, off unless this Sim has some, then a menu each
      const accHtml = sp => {
        ph.accOn ??= !!Object.keys(sp.acc || {}).length;
        const at = `${{Child: 1, Teen: 2, Elder: 4}[ph.age] || 3}${sp.sex}`, made = customNow(sp.sex, ph.age || "Adult")?.acc || [];   // (P3)
        return `<label class="sc-check"><input type="checkbox" id="scPhAcc"${ph.accOn ? " checked" : ""}> Glasses and jewellery</label>`
          + accSaid(ph)
          + (PHOTO_ONLINE && ph.L && ph.glasses ? `<div class="sc-tools"><button type="button" class="btn small" data-ph-online="glasses" title="Mod The Sims' newest glasses, closest to the photo first">Find glasses online…</button></div>` : "")
          + (ph.accOn ? `<div class="sc-mvrow">` + ACC_MENUS.map(([k, t]) => field(t, `<select id="scPhAcc-${k}"><option value="">None</option>`
             + Object.entries(ACC[k] || {}).filter(([key, x]) => x.at[at] || sp.acc?.[k] === key).map(([key, x]) => `<option value="${esc(key)}"${sp.acc?.[k] === key && !made.some(x => x.id === sp.macc?.[k]) ? " selected" : ""}>${esc(x.name)}</option>`).join("")
             + made.filter(x => x.menu === k).map(x => `<option value="c:${x.id}:${esc(x.look)}"${sp.macc?.[k] === x.id ? " selected" : ""}>${esc(x.name)} (custom)</option>`).join("") + `</select>`)).join("") + `</div>` : "") + lensHtml(ph, sp);
      };
      const settings = () => {
        const sp = ph.spec, opt = (list, v) => list.map(([k, t]) => `<option value="${k}"${k === v ? " selected" : ""}>${t}</option>`).join("");
        if (ph.id && sp?.v === 2 && (!ph.game || madeHair(sp.style) && ph.game.hairOf !== sp.style)) { ph.game ||= {}; photoGameState(ph).then(() => { if (box.isConnected) settings(); }); }
        if (!sp) return;   // (a run that failed meanwhile: nothing to show; audit 20 Dec)
        const ae = document.activeElement, d = ae?.dataset || {};   // (8.35: the control in use keeps the focus through the redraw)
        const keep = !set.contains(ae) ? "" : ae.id ? "#" + CSS.escape(ae.id) : d.phGrp ? `[data-ph-grp="${d.phGrp}"]` : d.phSlider ? `[data-ph-slider="${d.phSlider}"]` : d.phTab ? `[data-ph-tab="${d.phTab}"]` : "";
        const grp = store.get("scPhGroup", "nose");
        set.inert = !!ph.making;   // (redrawn mid-run by a list arriving: still not to be saved or moved; audit 20 Dec)
        // (Phase 2, 2.1) custom items listed after the game's in each menu, as "c:<GUID>" (the game's value is kept beside it)
        const cu = customNow(sp.sex, ph.age || "Adult") || (customLoad(sp.sex, ph.age || "Adult").then(t => { if (t && box.isConnected && ph.spec === sp) settings(); }), null);
        const copt = (list, v) => (list || []).map(it => `<option value="c:${it.id}"${it.id === v ? " selected" : ""}>${esc(it.name)} (custom)</option>`).join("");
        const cmk = sp.cmk || {}, beardC = cmk.beard || cmk.stubble || "";
        const P = {face: "", col: "", wear: "", more: "", end: ""};   // (13 Dec 2026: the settings in tabs)
        P.face = field("Name", `<input type="text" id="scPhName" maxlength="60" value="${esc(sp.name)}">`)
          + (ph.faces?.length > 1 ? field("Face", `<select id="scPhFace">${ph.faces.map((_, k) => `<option value="${k}"${k === ph.pick ? " selected" : ""}>Face ${k + 1}</option>`).join("")}</select>`) : "");   // (8.35: as well as a click on the photo)
        P.col += `<div class="sc-mvrow">${field("Skin", `<select id="scPhTone">${opt(TONES, sp.skin ? "" : sp.tone)}${copt(cu?.skin, sp.skin)}${sp.skin && !cu?.skin?.some(x => x.id === sp.skin) ? `<option value="c:${sp.skin}" selected>Custom skin</option>` : ""}</select>`)}`
          + `${field("Eyes", `<select id="scPhEye">${opt(EYES, sp.eyeg ? "" : sp.eye)}${copt(cu?.eye, sp.eyeg)}${sp.eyeg && !cu?.eye?.some(x => x.id === sp.eyeg) ? `<option value="c:${sp.eyeg}" selected>Custom eyes</option>` : ""}</select>`)}`
          + `${field("Hair colour", `<select id="scPhHair">${opt(HAIRS, sp.hairg ? "" : sp.hair)}${copt(cu?.hair, sp.hairg)}${sp.hairg && !cu?.hair?.some(x => x.id === sp.hairg) ? `<option value="c:${sp.hairg}" selected>Custom colour</option>` : ""}</select>`)}`
          + `${field("Brows", `<select id="scPhBrow">${opt(BROWS, cmk.brows ? "" : sp.brow)}${copt(cu?.makeup?.brows, cmk.brows)}</select>`)}`
          + (sp.sex === "m" ? field("Facial hair", `<select id="scPhBeard">${beardOpt(ph, sp)}${solidOpt(ph, sp)}${opt(BEARDS, beardC || sp.fhair || sp.solid ? null : sp.beard || "")}${copt([...(cu?.makeup?.beard || []), ...(cu?.makeup?.stubble || [])], beardC)}</select>`) : "") + `</div>`
          + beardHtml(ph, sp)
          + (ph.codes && ph.L ? `<p class="hint" title="Colours read from the photo, before the game's nearest were picked">From the photo: `
             + [["skin", "Skin"], ["eye", "eyes"], ["hair", "hair"]].filter(([k]) => ph.codes[k]).map(([k, t]) => `${t} <span style="display:inline-block;width:0.9em;height:0.9em;border-radius:2px;border:1px solid rgba(0,0,0,0.25);vertical-align:-0.1em;background:${ph.codes[k]}"></span>`).join(", ")
             + (ph.codes.ref ? " (hair and eyes evened by the white or grey you clicked)" : ph.codes.evened ? " (light evened by the whites of the eyes)" : "")
             + (ph.leadName ? `. Read from ${esc(ph.leadName)}, the best-lit photo` : "") + `.</p>` + colourCheckHtml(ph, sp, cu) : "")
          + (MAKEUP ? `<div class="sc-mvrow">` + MAKEUP_KINDS.map(([k, t]) => field(t, `<select id="scPhMk-${k}"><option value="">None</option>`
             + (MAKEUP[k]?.items || []).filter(i => gameHas(cu, i.tex) || sp.makeup?.[k] === i.tex).map(i => `<option value="${esc(i.tex)}"${!cmk[k] && sp.makeup?.[k] === i.tex ? " selected" : ""}>${esc(i.name)}${gameHas(cu, i.tex) ? "" : " (not in your game)"}</option>`).join("") + copt(cu?.makeup?.[k], cmk[k]) + `</select>`)).join("") + `</div>` : "");
        P.more += (ACC ? accHtml(sp) : "")
          + ageLinesHtml(ph, sp) + marksHtml(ph, sp);
        P.face += (photoFitAge(ph) === "Adult" && (ph.distinctFit || ph.id && (ph.sims || fromPhoto(ph))) ? `<label class="sc-check" title="Their stand-out features made stronger. Less like the photo."><input type="checkbox" id="scPhSims"${ph.sims ? " checked" : ""}> Bolder features, like a game Sim</label>` : "");
        P.wear += hairStyleHtml(sp) + outfitHtml(sp);
        P.face += (ph.L ? field("How closely to follow the photo", `<input type="range" id="scPhStrength" min="50" max="200" step="10" value="${Math.round(ph.strength * 100)}">`)
            + `<div class="sc-tools"><button type="button" class="btn small" id="scPhCloser" title="Tries more slider changes; about half a minute"${ph.finding ? " disabled" : ""}>Find a closer likeness</button></div>` : "")
          + `<div class="sc-seg" role="group" aria-label="Face sliders">${SLIDER_GROUPS.map(([k, t]) => `<button type="button" class="chip-btn${k === grp ? " on" : ""}" data-ph-grp="${k}" aria-pressed="${k === grp}">${t}</button>`).join("")}</div>`
          + shapeHint(sp) + faceSlidersHtml(sp, grp);   // (N4, N2)
        P.end += (ph.id ? photoCheckHtml(ph) : "")
          + (ph.id && ph.spec?.v === 2 ? photoGameHtml(ph) : "")
          + `<div class="sc-dlg-end">${ph.id ? `<button type="button" class="btn" id="scPhShare" title="One file to send to a friend with the tracker">Share</button><button type="button" class="btn" id="scPhDel">Remove this Sim</button>` : ""}<button type="button" class="btn${ph.id && !photoUnsaved(ph) ? "" : " primary"}" id="scPhSave">${ph.id ? "Save" : "Save and add to the scene"}</button></div>`
          + (ph.id ? "" : `<p class="hint">After saving, Put in the game is the next step here, in the same box.</p>`);;
        const TABS = [["face", "Face"], ["col", "Colours"], ["wear", "Hair and clothes"], ["more", "Extras"]];
        if (!TABS.some(t => t[0] === ph.tab)) ph.tab = "face";
        set.innerHTML = toneAskHtml(ph, sp) + `<div class="sc-seg sc-phtabs" role="tablist" aria-label="Settings">${TABS.map(([k, t]) => `<button type="button" class="chip-btn${k === ph.tab ? " on" : ""}" role="tab" id="scPhTab-${k}" data-ph-tab="${k}" aria-selected="${k === ph.tab}" aria-controls="scPhPane-${k}">${t}</button>`).join("")}</div>`
          + TABS.map(([k]) => `<div class="sc-phpane" role="tabpanel" id="scPhPane-${k}" aria-labelledby="scPhTab-${k}"${k === ph.tab ? "" : " hidden"}>${P[k] || `<p class="hint">Nothing here for this photo.</p>`}</div>`).join("")
          + P.end;
        drawColourCrops(set, ph);   // (Phase 4b: the photo's cheek, hair and eye beside the chosen colours)
        paintToneAsk(set, ph);   // (9.13)
        paintLens(set, ph);   // (P8)
        paintSolid(set, ph);   // (P9)
        paintHand(set, ph);   // (16 Dec 2026: their face, for placing marks by hand)
        set.querySelector("#scPhFace")?.addEventListener("change", e => { const k = +e.target.value; if (k === ph.pick || !ph.faces?.[k]) return; faceTaken(ph, k, run, () => { e.target.value = ph.pick; }); });
        if (keep && !set.contains(document.activeElement)) set.querySelector(keep)?.focus({preventScroll: true});
        const goGame = ph.goGame && ph.game?.recs && set.querySelector("#scPhGameGo");
        if (goGame) { ph.goGame = false; goGame.scrollIntoView({block: "center"}); goGame.focus({preventScroll: true}); }
        if (ph.handFocus) { ph.handFocus = false; set.querySelector("#scPhHandCv")?.focus(); }
        steps();
      };
      // (0.62) the face points' moves from the plain head, in the head's own units and axes, for points P (MediaPipe's,
      // on a picture w x h); several face points on one head point: their average
      const movesOf = (map, P, w, h) => {
        const pairs = [];
        for (let k = 0; k < Math.min(468, P.length); k++) if (map.vert[k] >= 0 && P[k]) pairs.push(k);
        if (pairs.length < 40) throw new Error("too few face points matched");
        const Q = pairs.map(k => [P[k].x * w, P[k].y * h, P[k].z * w]), R = pairs.map(k => map.L[k]);
        let laid = lay(Q, R);
        // (B, measuring only: PH.eyeSpan) sized by the outer eye corners (33, 263) instead of every point, so the photo's
        // proportions are read in eye spans, the anthropometry notes' unit (the most reliable span on a photo and a
        // mesh); the average moves it's set against must be read the same way (PH.avgOverride)
        if (PH.eyeSpan && P[33] && P[263] && map.L[33] && map.L[263]) {   // (the corners needn't be matched to head points)
          const d3 = (A, B) => Math.hypot(A[0] - B[0], A[1] - B[1], A[2] - B[2]), pt = q => [q.x * w, q.y * h, q.z * w];
          const sc = d3(laid[0], laid[laid.length - 1]) / (d3(Q[0], Q[Q.length - 1]) || 1);   // (lay's own size: a turn keeps distances)
          const f = d3(map.L[33], map.L[263]) / ((sc * d3(pt(P[33]), pt(P[263]))) || 1);
          const mr = [0, 1, 2].map(i => R.reduce((t, p) => t + p[i], 0) / R.length);
          laid = laid.map(p => p.map((x, i) => mr[i] + f * (x - mr[i])));
        }
        const by = new Map();
        pairs.forEach((k, j) => {
          const d = [(laid[j][0] - R[j][0]) / map.S * map.flip, -(laid[j][2] - R[j][2]) / map.S * map.flip, -(laid[j][1] - R[j][1]) / map.S], v = map.vert[k];
          const was = by.get(v) || [0, 0, 0, 0];
          by.set(v, [was[0] + d[0], was[1] + d[1], was[2] + d[2], was[3] + 1]);
        });
        return new Map([...by].map(([v, s]) => [v, [s[0] / s[3], s[1] / s[3], s[2] / s[3]]]));
      };
      const clip = d => d.map(x => Math.max(-0.99, Math.min(0.99, x)));
      // (646, 28 Dec 2026) the average person's moves on a teen's or child's plain head: the average grown-up put back together as face points
      // (the adult head's own, moved by the averages), made a child for a child (photo_young.json: how each point shifts across and down, in face widths, from
      // published measurements at 5 to 11; teens are within a third of a spread of grown-ups), and laid on that age's head as a photo is
      const youngAverage = async (map, sex, age, avg) => {
        const grown = await headMap(sex, "Adult"), P = grown.L.map((p, k) => {
          const a = grown.vert[k] >= 0 && k < 468 ? avg[grown.vert[k]] : null;
          return a ? {x: p[0] + a[0] * grown.S * grown.flip, y: p[1] - a[2] * grown.S, z: p[2] - a[1] * grown.S * grown.flip} : null;
        });
        PH.grownPoints = {P: P.map(p => p && [p.x, p.y, p.z]), L: grown.L.slice(0, 468)};   // (tools/young_faces.py reads them)
        if (age === "Child") {
          const t = PH.youngOverride?.[sex] || (await (PH.youngP ||= fetch("/studio/photo_young.json").then(r => r.json()).then(a => { if (!a?.[sex]) throw new Error("no children's shape"); return a; },
                                                                                          e => { PH.youngP = null; throw e; })))[sex];
          const wide = Math.hypot(...["x", "y", "z"].map(c => grown.L[454]["xyz".indexOf(c)] - grown.L[234]["xyz".indexOf(c)]));
          P.forEach((p, k) => { const d = t[k]; if (p && d) { p.x += d[0] * wide; p.y += d[1] * wide; } else P[k] = null; });
        }
        return Object.fromEntries(movesOf(map, P, 1, 1));
      };
      // (0.67, B14) what the fit aims at: the photo's own point moves on the plain Sim head (raw), or, with PH.distinct, what
      // makes this person themselves: the average person's moves for their sex taken off first (photo_average_moves.json,
      // from the tuning portraits), so the Sim starts from the game's own face instead of being pushed towards a human
      // one it can't reach (B13: that push is mostly real anatomy, much of it depth the sliders can't make). Measuring
      // only until people's choices settle it (B12).
      const photoWant = async (map, sex, ph, own = false) => {
        // (Phase 4b, 2b, measuring only: PH.pointsFor) another face model's points for this photo, neutral and face on,
        // each with the average person's beside them (base): what it asks for is the difference
        // (alt.depth: only its depth, the photo's own points for across and up)
        const alt = own ? null : PH.pointsFor?.(ph);
        if (alt && !alt.depth) {
          const raw = movesOf(map, alt.L, alt.w, alt.h), base = movesOf(map, alt.base, alt.w, alt.h), want = new Map();
          for (const [v, d] of raw) { const b = base.get(v); if (b) want.set(v, d.map((x, i) => x - b[i])); }
          return {raw, want, rows: [...want.keys()], neutral: true};
        }
        if (alt) {
          const got = await photoWant(map, sex, {...ph, L: ph.L}, true), araw = movesOf(map, alt.L, alt.w, alt.h), base = movesOf(map, alt.base, alt.w, alt.h);
          for (const [v, d] of got.want) { const a = araw.get(v), b = base.get(v); if (a && b) d[1] = a[1] - b[1]; }
          return got;
        }
        const raw = movesOf(map, ph.L, ph.cv.width, ph.cv.height);
        const age = photoFitAge(ph);
        if (!(PH.distinct ?? PHOTO_DISTINCT) || age !== "Adult" && PH.grownOnly) return {raw, want: raw, rows: [...raw.keys()]};   // (PH.grownOnly: the way before 28 Dec 2026, for measuring)
        const avg = PH.avgOverride?.[sex] || (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).then(a => { if (!a?.[sex]) throw new Error("no average moves"); return a; },
                                                                                   e => { PH.avgP = null; throw e; })))[sex];   // (B: PH.avgOverride, measuring only)
        const mine = age === "Adult" ? avg : await youngAverage(map, sex, age, avg);
        const want = new Map();
        for (const [v, d] of raw) { const a = mine[v]; if (a) want.set(v, d.map((x, i) => x - a[i])); }   // (points the average lacks are left out)
        return {raw, want, rows: [...want.keys()]};
      };
      // (13 Dec 2026, more photos) which way a face in a photo is turned, from the face model's own depth: the line
      // between the cheeks' outer edges (points 234 and 454) as an angle, 0 face on, in drawHead's turn (PH.yawSign:
      // measuring only)
      // The face model reads big turns as less than they are, so its reading is mapped back by what it read on a drawn
      // Sim turned by known angles (13 Dec 2026: 0.25 read as 0.245, 0.5 as 0.445, 0.9 as 0.676, 1.2 as 0.92)
      const YAW_READ = [[0, 0], [0.245, 0.25], [0.445, 0.5], [0.676, 0.9], [0.92, 1.2]];
      const faceYaw = L => {
        if (!L?.[234] || !L?.[454]) return 0;
        const r = (PH.yawSign ?? 1) * Math.atan2(L[454].z - L[234].z, L[454].x - L[234].x), a = Math.abs(r);
        let k = YAW_READ.findIndex(p => p[0] >= a);
        if (k < 1) k = k === 0 ? 1 : YAW_READ.length - 1;
        const [x0, y0] = YAW_READ[k - 1], [x1, y1] = YAW_READ[k];
        return Math.sign(r) * Math.min(1.5, y0 + (a - x0) * (y1 - y0) / (x1 - x0));
      };
      // (13 Dec 2026) the other photos of the same person, each read at its own angle: what its face points ask for
      // (target, less the plain head's own look at that angle and expression: base) and how much each axis counts.
      // A turned face shows depth (how far the nose and chin come forward) that a face-on photo can't, and less of the
      // face's width; so depth counts more the more it's turned, width less. Rows: the face-on photo's.
      const extraViews = async (n, map, sex, rows) => {
        const out = [], mw = PH.moreW ?? 1, dw = PH.depthW ?? 2;
        if (!mw) return out;
        for (const m of ph.more || []) {
          if (!m.L || m.kind === "back" || leftOut(m) && !PH.weak || n !== ph.run) continue;   // (PH.weak: the way before 28 Dec 2026, for measuring)
          const turn = [m.yaw, 0];
          if (m.exprOf !== m.src) { m.expr = PH.moreExpr === false ? ph.expr : await photoExpr(m).catch(() => null); m.exprOf = m.src; }   // (13 Dec 2026: its own expression, a smile in one photo and not another)
          let base = null;
          try {
            const plain = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2};
            const f0 = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(plain))}`);
            const L0 = !f0?.error && (await (await faceModelOnce()).detect((await drawHead(f0.face, PH_SIZE, {...map.opts, expr: m.expr, turn})).cv)).faceLandmarks?.[0];
            if (L0) base = movesOf(map, L0, PH_SIZE, PH_SIZE);
          } catch (e) { console.warn("photo Sim: another photo's angle couldn't be drawn", e); }
          if (!base || n !== ph.run) continue;
          let want;
          try { ({want} = await photoWant(map, sex, {...ph, L: m.L, cv: m.src})); } catch (e) { console.warn("photo Sim: another photo couldn't be read", e); continue; }
          const c2 = Math.cos(m.yaw) ** 2, s2 = 1 - c2, wt = [mw * c2, mw * (c2 + dw * s2), mw];
          out.push({m, turn, base, rows: rows.map(v => { const a = want.get(v), b = base.get(v); return a && b ? a.map((x, i) => x - b[i]) : null; }), wt});
        }
        return out;
      };
      // the face-on photo's moves (a, rows of [x, y, z]) and the other photos' joined, axis by axis by their weights
      const joinViews = (a, views, pick) => a.map((d, j) => d.map((x, i) => {
        let t = x, w = 1;
        for (const vw of views) { const y = pick(vw, j); if (y) { t += vw.wt[i] * y[i]; w += vw.wt[i]; } }
        return t / w;
      }));
      // (0.67, B14 step 3) with PH.carry as well, the distinct fit carried across to the Sims: each slider becomes real
      // Sims' mean plus the person's distinct value times (real Sims' spread / people's spread), times PH.styleGain
      // (photo_average_moves.json's carry table). So gain 1 makes them as unusual among Sims as they are among people,
      // gain 0 is the average Sim, and above 1 is B4's Sims-style face.
      // (0.71) st: the Sims-style face's settings (SIMS_STYLE) instead of the measuring ones in PH
      const carryAcross = async (fit, sex, st = null) => {
        const c = (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).catch(e => { PH.avgP = null; throw e; })))?.carry?.[sex];   // (read here too: a measuring run can skip photoWant's reading)
        if (!c) throw new Error("no carry table");
        const o = st || {gain: PH.styleGain, fewTop: PH.fewTop, fewPush: PH.fewPush, fewKeep: PH.fewKeep, limit: PH.styleLimit ?? PH.limit};
        const g = o.gain ?? 1, lim = o.limit ?? 1, out = {...fit};
        // fewTop (B4, the artist's way, as the anthropometry session read Rod Humble's Sim): only the few features
        // furthest from people's average (in people's spread, past 1 SD; the three noisy sliders left out) are pushed,
        // each to fewPush of real Sims' spread from their mean; the rest stay at the average Sim.
        const few = o.fewTop ? new Set(Object.entries(c).filter(([k, e]) => !/^uumod(eyesinout|nosenostrilsnarrwide|mouthliprosebudu)$/.test(k) && e[2] > 0)
          .map(([k, e]) => [k, (fit[k] || 0) / e[2]]).filter(([, z]) => Math.abs(z) >= 1)
          .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, o.fewTop).map(([k]) => k)) : null;
        for (const [k, [mean, scale, , gsd]] of Object.entries(c)) {
          // (0.71) fewKeep: the carried face kept, and only the few features pushed further (never less than carried)
          const carried = scale * g * (fit[k] || 0);
          const d = few ? (few.has(k) ? Math.sign(fit[k]) * Math.max(o.fewKeep ? Math.abs(carried) : 0, (o.fewPush ?? 2) * gsd) : (o.fewKeep ? carried : 0)) : carried;
          const v = Math.max(-lim, Math.min(lim, mean + d));
          if (Math.abs(v) >= 1e-3) out[k] = +v.toFixed(4); else delete out[k];
        }
        return out;
      };
      // (0.71) the other way, for a saved photo Sim with no fit to hand: what's distinct about them back from a carried
      // face (exact where nothing was held at the limit; the few pushed features come back as carried ones)
      const uncarry = async (fit, sex, st = null) => {
        const c = (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).then(a => { if (!a?.carry) throw new Error("no carry table"); return a; },
                                                                                        e => { PH.avgP = null; throw e; })))?.carry?.[sex];
        if (!c) throw new Error("no carry table");
        const g = st?.gain ?? 1, out = {...fit};
        for (const [k, [mean, scale]] of Object.entries(c)) {
          if (!(scale * g)) continue;
          const d = ((fit[k] || 0) - mean) / (scale * g);
          if (Math.abs(d) >= 1e-3) out[k] = +d.toFixed(4); else delete out[k];
        }
        return out;
      };
      // (0.62) Find a closer likeness: many slider changes from fit, each drawn as the dialog draws the Sim and kept only
      // if the face recogniser finds it more like the photo and its face points stay as close (within 15%), so it
      // can't wander off the photo's shape to please the recogniser. Gives the best fit found (fit itself if none).
      // (0.63) measured on ten portraits with two face recognisers that don't steer it (OpenCV's SFace and FaceNet), 40
      // tries each: CMA-ES 0.226 / 0.230 against the random changes' 0.204 / 0.203; the head's angle matched first
      // +0.003 / +0.006; 120 tries 0.267 / 0.284. Not kept (the two disagreed, or the change was within the runs'
      // spread: any change to the search's path moves the averages by up to 0.02): sliders to 1.5, face templates,
      // grey, inside the outline only, mirrored and rescaled, face-part outlines, facial hair picked by the recogniser.
      // Throws if the recogniser or the drawing fails; ph.likeness is [before, after], or null when nothing was compared.
      const closer = async (n, tries, fit0, tick = null) => {
        ph.likeness = null;
        const live = () => n === ph.run && box.isConnected;   // (a new photo, or the dialog closed: stop)
        const spec = ph.spec, map = await headMap(spec.sex, photoFitAge(ph)), {want, rows} = await photoWant(map, spec.sex, ph);
        const how = {turn: true, grey: false, oval: false, aug: false, method: "cma", ...(PH.score || {})};
        {
          const lim = PH.limit ?? 1, names = Object.keys(S.photoSliders || fit0).filter(nm => ((PH.templates ?? 0) > 0 || !/^[A-Z]/.test(nm)) && Math.abs(fit0[nm] || 0) <= lim);   // (N4: one moved past the fit's range by hand stays)
          const fo = {grey: how.grey, oval: how.oval, aug: how.aug}, want0 = await faceFeatures(ph.src, ph.L, fo), lm = await faceModelOnce();
          if (!want0 || !names.length) return fit0;
          const draw = async (fit, turn) => {
            const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({...spec, acc: undefined, fit, v: ph.fitV ?? spec.v}))}`);   // (0.70c: glasses left off while fitting, so they can't move the face points)
            if (f?.error) throw new Error(f.error);
            const h = await drawHead(f.face, 360, {...map.opts, hair: true, turn, expr: ph.expr});
            return {h, L: (await lm.detect(h.cv)).faceLandmarks?.[0]};
          };
          // (the head's angle in the photo: a few turns tried once, the one whose face points lie best on the photo's)
          let turn = null;
          if (how.turn) {
            const P = ph.L.slice(0, 468).map(q => [q.x * ph.cv.width, q.y * ph.cv.height]);
            const off = L => { const Q = L.slice(0, 468).map(q => [q.x * 360, q.y * 360]), [c, s2, tx, ty] = laySimilar(Q, P), e = Math.hypot(P[33][0] - P[263][0], P[33][1] - P[263][1]) || 1;
              return Q.reduce((t, q, k) => t + Math.hypot(c * q[0] - s2 * q[1] + tx - P[k][0], s2 * q[0] + c * q[1] + ty - P[k][1]), 0) / Q.length / e; };
            let best = Infinity;
            for (const yw of [-0.45, -0.3, -0.15, 0, 0.15, 0.3, 0.45]) for (const pt of [-0.2, 0, 0.2]) {
              if (!live()) return fit0;
              const {L} = await draw(fit0, [yw, pt]);
              const e = L ? off(L) : Infinity;
              if (e < best) { best = e; turn = [yw, pt]; }
            }
            if (turn && !turn[0] && !turn[1]) turn = null;
          }
          const look = async fit => {
            const {h, L} = await draw(fit, turn);
            if (!L) return null;
            let gap = 0;
            if (!turn) {   // (the face points against the photo's, front on: the guard against wandering off its shape)
              const seen = movesOf(map, L, 360, 360);
              let m = 0;
              for (const v of rows) { const a2 = seen.get(v), w = want.get(v); if (a2) { gap += Math.hypot(a2[0] - w[0], a2[2] - w[2]); m++; } }
              gap = m ? gap / m : 9;
            } else {   // (turned: the face points laid on the photo's, in eye spans)
              const P = ph.L.slice(0, 468).map(q => [q.x * ph.cv.width, q.y * ph.cv.height]), Q = L.slice(0, 468).map(q => [q.x * 360, q.y * 360]), [c, s2, tx, ty] = laySimilar(Q, P);
              gap = Q.reduce((t, q, k) => t + Math.hypot(c * q[0] - s2 * q[1] + tx - P[k][0], s2 * q[0] + c * q[1] + ty - P[k][1]), 0) / Q.length / (Math.hypot(P[33][0] - P[263][0], P[33][1] - P[263][1]) || 1);
            }
            return {alike: faceAlike(want0, await faceFeatures(asSeen(h.cv), asSeenPts(L), fo)), gap};   // (0.72c: as a camera sees the Sim)
          };
          // (0.67) each slider kept within that many of real Sims' spreads (the carry table) of where the search started,
          // so it can only refine the face it was given. (Round 3 of people's choices, 9 Dec: held within one spread beat
          // the free search 22 to 5, so the button holds it; PH.searchHold 0 is the free search, for measuring.)
          const holdBy = PH.searchHold ?? PHOTO_SEARCH_HOLD;
          const sdOf = holdBy > 0 ? (await (PH.avgP ||= fetch("/studio/photo_average_moves.json").then(r => r.json()).then(a => { if (!a?.carry) throw new Error("no carry table"); return a; },
                                                                                       e => { PH.avgP = null; throw e; })).catch(() => null))?.carry?.[spec.sex] : null;
          if (holdBy > 0 && !sdOf) return fit0;   // (the table couldn't be read: no search rather than a free one)
          const hold = sdOf ? Object.fromEntries(Object.entries(sdOf).map(([k, e]) => [k, [(fit0[k] || 0) - holdBy * e[3], (fit0[k] || 0) + holdBy * e[3]]])) : null;
          const clampFit = fit => { for (const nm of Object.keys(fit)) { if (Math.abs(fit0[nm] || 0) > lim) continue; const tpl = /^[A-Z]/.test(nm), h = hold?.[nm];
            let v = Math.max(tpl ? 0 : -lim, Math.min(tpl ? 1 : lim, fit[nm]));
            if (h) v = Math.max(h[0], Math.min(h[1], v));
            fit[nm] = Math.round(v * 1e4) / 1e4; } return fit; };
          const start = await look(fit0);
          if (!start) return fit0;   // (no face found on the drawn Sim: nothing to compare against)
          let best = {fit: {...fit0}, ...start};
          const gap0 = best.gap, from = best.alike, guard = how.guard !== false, ok = r2 => r2 && (!guard || r2.gap <= gap0 * 1.15);   // (guard off: the bench's cheat upper bound only)
          let seed = 1 + (ph.L.length * 7919 + Math.round(ph.L[1].x * 1e6) + 104729 * (PH.seed || 0)) % 2147483646;   // (PH.seed: the bench's other seeds)   // (the same photo always searches the same way)
          const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
          const gauss = () => { const u = Math.max(1e-9, rnd()), v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
          if (how.method === "cma") {
            // separable CMA-ES (Ros and Hansen 2008): a population each round round the mean, each slider's own spread
            // learned from the better half; the guard counts as a penalty
            const D = names.length, lam = 4 + Math.floor(3 * Math.log(D)), mu = lam >> 1;
            const w = Array.from({length: mu}, (_, i) => Math.log(mu + 0.5) - Math.log(i + 1)), ws = w.reduce((t, x) => t + x, 0), wn = w.map(x => x / ws), mueff = 1 / wn.reduce((t, x) => t + x * x, 0);
            const cs = (mueff + 2) / (D + mueff + 5), ds = 1 + cs + 2 * Math.max(0, Math.sqrt((mueff - 1) / (D + 1)) - 1), cc = 4 / (D + 4), c1 = 2 / ((D + 1.3) ** 2 + mueff) * (D + 2) / 3;
            const cmu = Math.min(1 - c1, 2 * (mueff - 2 + 1 / mueff) / ((D + 2) ** 2 + mueff) * (D + 2) / 3), chi = Math.sqrt(D) * (1 - 1 / (4 * D) + 1 / (21 * D * D));
            let m = names.map(nm => best.fit[nm] || 0), sig = PH.searchSig ?? 0.2;
            const C = new Float64Array(D).fill(1), pc = new Float64Array(D), ps = new Float64Array(D);
            for (let used = 0; used < tries && live();) {
              const pop = [];
              for (let k = 0; k < lam && used < tries && live(); k++, used++) {
                const z = names.map(() => gauss()), x = m.map((v, i) => v + sig * Math.sqrt(C[i]) * z[i]);
                const fit = clampFit({...best.fit, ...Object.fromEntries(names.map((nm, i) => [nm, x[i]]))});
                const r2 = await look(fit), score = r2 ? r2.alike - (guard ? 4 * Math.max(0, r2.gap - gap0 * 1.15) : 0) : -9;
                // (the step as drawn, before holding the sliders in range: measured that way; the textbook's clamped
                // step and generation count changed the path and came out mixed, 0.278 / 0.260 against 0.267 / 0.284)
                pop.push({z, x: names.map(nm => fit[nm]), score});
                if (ok(r2) && r2.alike > best.alike) best = {fit, ...r2};
                tick?.(used + 1, tries);
              }
              if (pop.length < mu) break;
              pop.sort((p, q) => q.score - p.score);
              const old = m;
              m = names.map((_, i) => pop.slice(0, mu).reduce((t, p, j) => t + wn[j] * p.x[i], 0));
              const zm = names.map((_, i) => pop.slice(0, mu).reduce((t, p, j) => t + wn[j] * p.z[i], 0));
              for (let i = 0; i < D; i++) ps[i] = (1 - cs) * ps[i] + Math.sqrt(cs * (2 - cs) * mueff) * zm[i];
              const psn = Math.hypot(...ps), hs = psn / Math.sqrt(1 - (1 - cs) ** (2 * (used / lam + 1))) < (1.4 + 2 / (D + 1)) * chi ? 1 : 0;
              for (let i = 0; i < D; i++) {
                pc[i] = (1 - cc) * pc[i] + hs * Math.sqrt(cc * (2 - cc) * mueff) * (m[i] - old[i]) / sig;
                C[i] = (1 - c1 - cmu) * C[i] + c1 * pc[i] * pc[i] + cmu * pop.slice(0, mu).reduce((t, p, j) => t + wn[j] * ((p.x[i] - old[i]) / sig) ** 2, 0);
              }
              sig *= Math.exp((cs / ds) * (psn / chi - 1));
              sig = Math.max(0.02, Math.min(0.6, sig));
            }
          } else {
            for (let t = 0; t < tries && live(); t++) {
              const fit = {...best.fit}, step = 0.3 - 0.2 * t / tries;
              for (let j = 0, many = 1 + Math.floor(rnd() * 3); j < many; j++) {
                const nm = names[Math.floor(rnd() * names.length)];
                fit[nm] = (fit[nm] || 0) + (rnd() * 2 - 1) * step;
              }
              const r2 = await look(clampFit(fit));
              if (ok(r2) && r2.alike > best.alike) best = {fit, ...r2};
              tick?.(t + 1, tries);
            }
          }
          ph.likeness = [from, best.alike];
          return Object.fromEntries(Object.entries(best.fit).filter(([, v]) => Math.abs(v) >= 1e-4));
        }
      };
      // (0.67, B1, the cheap baseline) The photo's smile and open mouth from MediaPipe's face shapes; the mouth and chin
      // points then count for less in the fit (1 - PH.smile x the larger of the two), so a smile doesn't become wide-mouth
      // and jaw sliders. Off (null) while PH.smile is 0 or the face isn't found again.
      // the photo's face shapes (MediaPipe's 52), once a photo and face; null if the face isn't found again
      const photoShapes = async (o = ph) => {   // (13 Dec 2026: o, another photo of theirs, each read for its own expression)
        if (o.bsSrc === o.src && o.bsPick === o.pick) return o.bs;   // (0.72c: keyed on the photo itself, not its name as text)
        let bs = null;
        try {   // (on a square round the face already found, as findFaces looks again: a small face in a full-length photo is found there)
          const kept = PH.fmP && await PH.fmP;
          if (kept?.lost()) PH.fmP = null;   // (its worker stopped: made again)
          const fm = await (PH.fmP ||= faceMoveModel().catch(e => { PH.fmP = null; throw e; })), W = o.src.width, H = o.src.height;
          const xs = o.L.slice(0, 468).map(q => q.x * W), ys = o.L.slice(0, 468).map(q => q.y * H);
          const side = 1.8 * Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys), 8);
          const x0 = (Math.max(...xs) + Math.min(...xs)) / 2 - side / 2, y0 = (Math.max(...ys) + Math.min(...ys)) / 2 - side / 2;
          const crop = document.createElement("canvas"); crop.width = crop.height = 512;
          const g = crop.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, 512, 512); g.drawImage(o.src, x0, y0, side, side, 0, 0, 512, 512);   // (the photo, not the dialog's copy with face boxes drawn on it)
          const r = await fm.detect(crop), L = r.faceLandmarks?.[0];
          const near = L && Math.hypot(x0 + L[1].x * side - o.L[1].x * W, y0 + L[1].y * side - o.L[1].y * H) < 0.1 * side;   // (the same face: nose tips close)
          if (near) bs = Object.fromEntries((r.faceBlendshapes?.[0]?.categories || []).map(c => [c.categoryName, c.score]));
        } catch (e) { console.warn("face shapes:", e); }
        o.bsSrc = o.src; o.bsPick = o.pick; o.bs = bs;
        return bs;
      };
      // (0.67, B1) the photo's expression as the game's blend shapes (faceFrom, without where they look), scaled by
      // PH.expr; null when off or not found. The fit then takes the expression's own moves off the photo's, and the
      // rounds and the likeness search draw the Sim wearing it, so a smile isn't fitted as face shape. Saved neutral.
      const photoExpr = async (o = ph) => {
        const amt = PH.expr ?? PHOTO_EXPR;
        if (!(amt > 0)) return null;
        const bs = await photoShapes(o);
        if (!bs) return null;
        const w = faceFrom(bs), out = {};
        for (const [k, v] of Object.entries(w)) if (!/^look_/.test(k) && Math.abs(v * amt) >= 0.02) out[k] = v * amt;
        return Object.keys(out).length ? out : null;
      };
      const smileWeights = async (map, rows, n) => {
        if (!(PH.smile > 0)) return null;
        const bs = await photoShapes();
        if (!bs || n !== ph.run) return null;
        const e = Math.max(bs.mouthSmileLeft || 0, bs.mouthSmileRight || 0, bs.jawOpen || 0);
        const keep = Math.max(0, 1 - PH.smile * e), low = new Set();
        for (const k of MOUTH_POINTS) if (map.vert[k] >= 0) low.add(map.vert[k]);
        return rows.map(v => low.has(v) ? +keep.toFixed(3) : 1);
      };
      // (0.67a, the ground-truth finding) The face model's points follow a Sim's true face shape only weakly (slope 0.0-0.4,
      // R^2 mostly under 0.3 on 16 drawn game Sims), so moves read from them and fitted as head-point moves lose most of
      // the shape. Instead each slider's effect is measured as the face model sees it: the plain head drawn with the
      // slider at +1 and at -1, its points found, their moves kept per head point. The fit then matches the photo's
      // points with those, so both sides are seen through the same model. Once per sex a session (about 80 drawings).
      const lmBasis = async (sex, map, n) => {
        const key = sex + "|" + JSON.stringify(map.opts);
        if (PH.lmb?.key === key) return PH.lmb;
        const lm = await faceModelOnce(), names = Object.keys(S.photoSliders || {}).filter(nm => !/^[A-Z]/.test(nm));
        const seenAt = async fit => {
          const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({name: "", sex, fit, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2}))}`);
          if (f?.error) throw new Error(f.error);
          const L = (await lm.detect((await drawHead(f.face, PH_SIZE, map.opts)).cv)).faceLandmarks?.[0];
          return L ? movesOf(map, L, PH_SIZE, PH_SIZE) : null;
        };
        const base = await seenAt({});
        if (!base) throw new Error("the face model couldn't find the plain head");
        const cols = {};
        for (const nm of names) {
          if (n !== undefined && n !== ph.run) return null;
          const one = [];
          for (const sgn of [1, -1]) {
            const s = await seenAt({[nm]: sgn});
            one.push(s ? new Map([...base].map(([v, b]) => [v, (s.get(v) || b).map((x, i) => x - b[i])])) : null);
          }
          if (one[0] && one[1]) cols[nm] = one;
        }
        return (PH.lmb = {key, names: Object.keys(cols), cols, base});
      };
      // the sliders (-lim..lim) whose seen moves best make target t (per row), each side its own column; a ridge on the
      // values (PH.lmRidge times the columns' mean strength); w: per-row weights, wz: the depth's weight
      const lmSolve = (B, rows, t, w, start = {}) => {
        const lim = PH.limit ?? 1, wz = 0.3, W = [1, wz, 1], D = B.names.length;
        const col = (nm, s) => rows.flatMap(v => B.cols[nm][s].get(v) || [0, 0, 0]);
        const P = B.names.map(nm => col(nm, 0)), N = B.names.map(nm => col(nm, 1));
        const wt = rows.flatMap((v, j) => W.map(a => a * (w ? w[j] : 1))), T = rows.flatMap((v, j) => t[j]);
        const dot = (a, b) => a.reduce((s, x, k) => s + wt[k] * x * b[k], 0);
        const pp = P.map(a => dot(a, a)), nn = N.map(a => dot(a, a));
        const lam = (PH.lmRidge ?? 0.02) * (pp.concat(nn).reduce((s, x) => s + x, 0) / (2 * D) || 1);
        const c = B.names.map(nm => Math.max(-lim, Math.min(lim, start[nm] || 0))), r = T.slice();
        const add = (i, x, sg) => { if (!x) return; const a = x > 0 ? P[i] : N[i], m = Math.abs(x) * sg; for (let k = 0; k < r.length; k++) r[k] -= m * a[k]; };
        c.forEach((x, i) => add(i, x, 1));
        for (let it = 0; it < 200; it++) {
          let moved = 0;
          for (let i = 0; i < D; i++) {
            add(i, c[i], -1);   // (its own share back in)
            const up = Math.min(lim, Math.max(0, dot(P[i], r) / (pp[i] + lam))), dn = Math.min(lim, Math.max(0, dot(N[i], r) / (nn[i] + lam)));
            const cu = -2 * up * dot(P[i], r) + up * up * (pp[i] + lam), cd = -2 * dn * dot(N[i], r) + dn * dn * (nn[i] + lam);
            const x = cu <= cd ? up : -dn;
            moved = Math.max(moved, Math.abs(x - c[i]));
            c[i] = x; add(i, x, 1);
          }
          if (moved < 1e-4) break;
        }
        const out = {};
        B.names.forEach((nm, i) => { if (Math.abs(c[i]) >= 1e-3) out[nm] = Math.round(c[i] * 1e4) / 1e4; });
        return out;
      };
      // what the columns predict for fit c, per row
      const lmPredict = (B, rows, fit) => rows.map(v => { const d = [0, 0, 0]; for (const [nm, x] of Object.entries(fit)) { const a = B.cols[nm]?.[x > 0 ? 0 : 1]?.get(v); if (a) for (let i = 0; i < 3; i++) d[i] += Math.abs(x) * a[i]; } return d; });
      const fitSeen = async (n, sex, map, want, rows, first, w) => {
        const B = await lmBasis(sex, map, n);
        if (!B || n !== ph.run) return null;
        let fit = lmSolve(B, rows, first, w);   // (first: the photo's moves less its expression's)
        const lm = await faceModelOnce();
        for (let r = 0; r < (PH.rounds ?? 3) && n === ph.run; r++) {   // (drawn, seen and corrected: the columns are only a straight-line guess)
          const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({name: "", sex, fit, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2}))}`);
          if (f?.error) break;
          const L = (await lm.detect((await drawHead(f.face, PH_SIZE, {...map.opts, expr: ph.expr})).cv)).faceLandmarks?.[0];
          if (!L) break;
          const seen = movesOf(map, L, PH_SIZE, PH_SIZE), pred = lmPredict(B, rows, fit);
          let off = 0, all = 0;
          const t = rows.map((v, j) => { const s2 = seen.get(v) || [0, 0, 0], a = want.get(v); return a.map((x, i) => { off += (x - s2[i]) ** 2; all += x * x; return pred[j][i] + x - s2[i]; }); });
          PH.stats.drawn = all > 0 ? +Math.sqrt(off / all).toFixed(4) : null;
          fit = lmSolve(B, rows, t, w, fit);
        }
        return fit;
      };
      // (0.67a) the learned mapping from the face points to the sliders (face_points_model.json, made by
      // tools\make_face_points_model.py from drawn faces): the points laid on the plain head's (turn, size and place
      // taken out), their moves scaled as in training, times the weights. PH.pmodel: the file, once a session. Measuring only:
      // the file is made locally on a scratch tracker and isn't in the repo (see studio\STAGE_LEDGER.md, 0.67a).
      const pointsModel = async () => PH.pmodel ||= (async () => {
        const r = await fetch("/studio/face_points_model.json");
        if (!r.ok) throw new Error("the face points model isn't there");
        const j = await r.json(), f32 = b => { const s = atob(b), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return new Float32Array(u.buffer); };
        for (const k of Object.keys(j.sexes)) for (const a of ["ref", "mx", "sx", "my", "W"]) j.sexes[k][a] = f32(j.sexes[k][a]);
        return j;
      })();
      const pointsFeatures = (M, P) => {   // (M: one sex's model; P: points in pixels, [x, y, z] each)
        const n = M.ref.length / 3, R = Array.from({length: n}, (_, k) => [M.ref[3 * k], M.ref[3 * k + 1], M.ref[3 * k + 2]]);
        const laid = lay(P.slice(0, n), R), x = new Float32Array(3 * n);
        for (let k = 0; k < n; k++) for (let i = 0; i < 3; i++) x[3 * k + i] = (laid[k][i] - R[k][i] - M.mx[3 * k + i]) / M.sx[3 * k + i];
        return x;
      };
      const pointsApply = (M, x, base) => {   // (sliders: base + W x; base: M.my for a first guess, or a fit to correct)
        const D = M.names.length, F = x.length, out = {}, lim = PH.limit ?? 1;
        for (let d = 0; d < D; d++) {
          let v = base[d];
          for (let f = 0; f < F; f++) v += M.W[f * D + d] * x[f];
          out[M.names[d]] = Math.round(Math.max(-lim, Math.min(lim, v)) * 1e4) / 1e4;
        }
        return out;
      };
      const fitPoints = async (n, sex) => {
        const J = await pointsModel(), M = J.sexes[sex];
        if (!M || n !== ph.run) return null;
        const P = ph.L.map(q => [q.x * ph.cv.width, q.y * ph.cv.height, q.z * ph.cv.width]), x0 = pointsFeatures(M, P);
        let fit = pointsApply(M, x0, M.my);
        const lm = await faceModelOnce(), map = await headMap(sex, photoFitAge(ph));
        for (let r = 0; r < (PH.pointRounds ?? 0) && n === ph.run; r++) {   // (drawn, seen and corrected: the change in the points, through the same weights)
          const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify({name: "", sex, fit, tone: ph.spec.tone, eye: ph.spec.eye, brow: "combed", hair: ph.spec.hair, v: 2}))}`);
          if (f?.error) break;
          const L = (await lm.detect((await drawHead(f.face, PH_SIZE, {...map.opts, hair: true, expr: ph.expr})).cv)).faceLandmarks?.[0];
          if (!L) break;
          const xs = pointsFeatures(M, L.map(q => [q.x * PH_SIZE, q.y * PH_SIZE, q.z * PH_SIZE])), dx = x0.map((v, i) => (v - xs[i]) * (PH.pointGain ?? 1));
          fit = pointsApply(M, dx, M.names.map(nm => fit[nm] || 0));
        }
        return Object.fromEntries(Object.entries(fit).filter(([, v]) => Math.abs(v) >= 1e-3));
      };
      const fitNow = async (n = ph.run) => {
        ph.fitV = undefined;   // (a fit left unfinished doesn't decide how the next tries are drawn)
        const sex = ph.spec.sex, spec = ph.spec, map = await headMap(sex, photoFitAge(ph));
        if (n !== ph.run) return;
        const {raw, want, rows, neutral} = await photoWant(map, sex, ph);
        let ask = rows.map(v => clip(want.get(v)));
        const w = await smileWeights(map, rows, n);   // (0.67, B1: a smiling or open mouth counts for less; null when off)
        const expr = await photoExpr();
        ph.expr = expr;   // (the likeness search draws with it too)
        if (n !== ph.run) return;
        if (expr) {   // (what the expression alone moves on the plain head, as the face model sees it, taken off the photo's moves)
          const plain0 = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: 2};
          const f0 = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(plain0))}`);
          if (n !== ph.run) return;
          const L0 = !f0?.error && (await (await faceModelOnce()).detect((await drawHead(f0.face, PH_SIZE, {...map.opts, expr})).cv)).faceLandmarks?.[0];
          if (L0) {
            const ex = movesOf(map, L0, PH_SIZE, PH_SIZE);
            if (neutral) for (const v of rows) want.set(v, want.get(v).map((x, i) => x + (ex.get(v) || [0, 0, 0])[i]));   // (neutral points: the expression the Sim is drawn with added, as a photo's own points carry it)
            ask = rows.map((v, j) => clip(want.get(v).map((x, i) => x - (ex.get(v) || [0, 0, 0])[i])));
            ph.exprMoves = ex;
          }
        } else ph.exprMoves = null;
        const views = (ph.more || []).length ? await extraViews(n, map, sex, rows) : [];   // (13 Dec 2026: the other photos)
        if (n !== ph.run) return;
        if (views.length) ask = joinViews(ask, views, (vw, j) => vw.rows[j]).map(clip);
        PH.views = views.length;
        const wb = w ? {w} : {};
        if (PH.lmAim && !PH.lmReg && !PH.lmFit) {   // (0.67a: each slider held towards the learned mapping's guess instead of 0; measuring for now)
          const g = await fitPoints(n, sex);
          if (n !== ph.run) return;
          if (g) { const k = PH.aimGain ?? 1; wb.aim = Object.fromEntries(Object.entries(g).map(([nm, v]) => [nm, +(v * k).toFixed(4)])); wb.aimHold = PH.lmAim; }
        }
        let got = null;
        if (PH.lmReg) {   // (0.67a: the learned mapping from the face points; measuring for now)
          PH.stats = {resid0: null, expr: ph.expr ? Object.keys(ph.expr).length : 0, moves: {rows, want: rows.map(v => raw.get(v).map(x => +x.toFixed(5)))},
                      L: ph.L.map(q => [+(q.x * ph.cv.width).toFixed(2), +(q.y * ph.cv.height).toFixed(2), +(q.z * ph.cv.width).toFixed(2)])};
          const fit = await fitPoints(n, sex);
          if (n !== ph.run || !fit) return;
          got = {fit, v: 2};
        } else if (PH.lmFit) {   // (0.67a: fitted through the face model's own view of each slider; measuring for now)
          PH.stats = {resid0: null, expr: ph.expr ? Object.keys(ph.expr).length : 0, moves: {rows, want: rows.map(v => raw.get(v).map(x => +x.toFixed(5)))}};
          const fit = await fitSeen(n, sex, map, want, rows, ask, w);
          if (n !== ph.run || !fit) return;
          got = {fit, v: 2};
        }
        got = got || await api("/api/studio/photo/fit", {sex, age: photoFitAge(ph), rows, d: ask, wz: 0.3, strength: ph.strength, limit: PH.limit ?? 1, templates: PH.templates ?? 0, ...wb});
        if (!PH.lmFit && !PH.lmReg) PH.stats = {resid0: got?.resid ?? null, expr: ph.expr ? Object.keys(ph.expr).length : 0,   // (0.67a: the bench's loss breakdown;
                    moves: {rows, want: rows.map(v => raw.get(v).map(x => +x.toFixed(5))),      // the moves seen, for the ground-truth test;
                            ...(ph.exprMoves ? {ex: rows.map(v => (ph.exprMoves.get(v) || [0, 0, 0]).map(x => +x.toFixed(5)))} : {})},   // 0.67 B1: the expression's own, taken off)
                    L: ph.L.map(q => [+(q.x * ph.cv.width).toFixed(2), +(q.y * ph.cv.height).toFixed(2), +(q.z * ph.cv.width).toFixed(2)])};
        if (got?.error) throw new Error(got.error);
        if (n !== ph.run) return;
        const fv = got.v === 2 ? 2 : 1;   // (0.64: which face model the fit is in; the photo Sim keeps it, and it's drawn with it)
        ph.fitV = fv;   // (until the fit is the photo Sim's: the likeness search draws its tries with it)
        // (0.62) draw, compare and adjust: the face model sees only part of a slider's change on the game's head (about
        // half, more for some, less for others), so the fitted head is drawn, its points found as the photo's were,
        // and what's still off is asked for again, a few rounds. Its target is the photo's own moves as the face model
        // saw them, scaled by How closely to follow the photo (150%, the default, is the photo as it is).
        const fitted = k => { if (n === ph.run) waitText(prog, `Fitting the game's face sliders: ${Math.round(100 * k / ((PH.rounds ?? 3) + 1))}%`); };   // (8.38)
        const rounds = PH.rounds ?? 3;   // (3: measured on ten portraits, the face recogniser 0.178 to 0.194 on average; more rounds settle at the same)
        if (rounds > 0 && !PH.lmFit && !PH.lmReg) {
          const k = ph.strength / 1.5, lm = await faceModelOnce();
          ask = ask.map(d => d.map(x => x * ph.strength));
          // (0.67, B11: with PH.bestRound, on by default, each round's fit is drawn and the one whose drawn face came
          // closest to what was asked is kept, one more drawing at the end for the last; on heads where the face model
          // barely sees a slider's change (girls' and teen girls' heads) the rounds otherwise keep asking for more until
          // sliders sit at their ends)
          const keepBest = PH.bestRound ?? true;
          let best = null;
          try { for (let r = 0; r < rounds + (keepBest ? 1 : 0) && n === ph.run; r++) {
            fitted(r);
            const plain = {name: "", sex, fit: got.fit || {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", v: fv};
            const f = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(plain))}`);
            if (f?.error || n !== ph.run) break;
            const h = await drawHead(f.face, PH_SIZE, {...map.opts, expr: ph.expr}), L = (await lm.detect(h.cv)).faceLandmarks?.[0];
            if (!L) break;
            const seen = movesOf(map, L, PH_SIZE, PH_SIZE);   // (with the photo's expression on, as in the photo)
            // (13 Dec 2026) each other photo's angle drawn too, and what's still off there joined with the face-on photo's
            const vseen = [];
            for (const vw of views) {
              const Lv = (await lm.detect((await drawHead(f.face, PH_SIZE, {...map.opts, expr: vw.m.expr, turn: vw.turn})).cv)).faceLandmarks?.[0];
              vseen.push(Lv ? movesOf(map, Lv, PH_SIZE, PH_SIZE) : null);
            }
            if (n !== ph.run) break;
            const off0 = rows.map(v => { const s2 = seen.get(v) || [0, 0, 0], w = want.get(v); return [0, 1, 2].map(i => k * w[i] - s2[i]); });
            const offs = views.length ? joinViews(off0, views, (vw, j) => { const sv = vseen[views.indexOf(vw)], t = vw.rows[j], v = rows[j], s2 = sv?.get(v), b2 = vw.base.get(v);
                                                                               return sv && t && s2 && b2 ? t.map((x, i) => k * x - (s2[i] - b2[i])) : null; }) : off0;
            { let off = 0, all = 0; rows.forEach((v, j) => { const w = want.get(v); for (let i = 0; i < 3; i++) { off += offs[j][i] ** 2; all += (k * w[i]) ** 2; } });
              PH.stats.drawn = all > 0 ? +Math.sqrt(off / all).toFixed(4) : null; }   // (how far the drawn face's points are from what was asked, this round)
            if (keepBest && PH.stats.drawn != null && (!best || PH.stats.drawn < best.drawn)) best = {got, drawn: PH.stats.drawn, round: r};
            if (r === rounds) break;   // (the last drawing only judges the last round's fit)
            ask = rows.map((v, j) => ask[j].map((x, i) => Math.max(-0.99 * ph.strength, Math.min(0.99 * ph.strength, x + (PH.gain ?? 1) * offs[j][i]))));
            // (sent as the first fit was, so a move can go as far: the server holds each within -1..1, then scales)
            const next = await api("/api/studio/photo/fit", {sex, age: photoFitAge(ph), rows, d: ask.map(d => d.map(x => x / ph.strength)), wz: 0.3, strength: ph.strength, limit: PH.limit ?? 1, templates: PH.templates ?? 0, ...wb});
            if (next?.error) break;
            got = next;
            PH.stats.resid = next.resid ?? null;
          } } catch (e) { console.warn("photo Sim: a round of adjusting failed, the fit before it is kept", e); }
          if (best && best.got !== got) { got = best.got; PH.stats.resid = got.resid ?? PH.stats.resid; }
          if (best) { PH.stats.drawn = best.drawn; PH.stats.bestRound = best.round; }
        }
        if ((PH.distinct ?? PHOTO_DISTINCT) && (PH.carry ?? PHOTO_CARRY) && (photoFitAge(ph) === "Adult" || !PH.grownOnly) && n === ph.run) {
          ph.distinctFit = {...(got.fit || {})};   // (0.71: kept, so the Sims-style face can be ticked on and off without fitting again)
          got = {...got, fit: await carryAcross(got.fit || {}, sex, ph.sims && photoFitAge(ph) === "Adult" && !PH.styleGain && !PH.fewTop ? SIMS_STYLE : null)};
          ph.carriedFit = got.fit;   // (0.74: the face as carried across; anything changed after it is kept when Sims-style is ticked)
        }
        if ((PH.tries ?? 0) > 0 && n === ph.run) {   // (the measuring runs)
          try { got = {fit: await closer(n, PH.tries, got.fit || {})}; } catch (e) { console.warn("photo Sim: the likeness search failed, the fit before it is kept", e); }
        }
        if (n === ph.run) { spec.fit = got.fit || {}; delete spec.shape; spec.v = fv; ph.fitV = undefined; }   // (0.64: a fresh fit's model, whatever the photo Sim was before)
      };
      const run = async () => {
        if (!ph.cv) return;
        const n = ++ph.run;
        stopLooking(); closeWard();
        if (!ph.making) ph.whole = ph.spec;   // (one overtaken half way isn't a Sim of theirs)
        const had = ph.whole, other = !!had && !!ph.madeFor && ph.madeFor.split(",")[0] !== String(ph.pick || 0), prev = had && !other && (ph.chose?.size || ph.choseFit?.size) ? had : null;   // (8.37, item 24: their own choices, kept)
        if (had && ph.madeFor) (ph.looks ??= {})[ph.madeFor] = {sp: had, chose: new Set(ph.chose || []), fit: new Set(ph.choseFit || [])};   // (1272: theirs at this age, for when they come back to it)
        if (other) ph.chose = ph.choseFit = null;   // (2388: another face in the photo is someone else: the first one's eyes, hair and marks went on them)
        set.inert = true;   // (0.74: the old settings can't be saved or moved while the new fit is made)
        ph.making = n;
        waitText(prog, "Finding the faces (the first time takes a few seconds)…");
        try {
          if (!ph.faces) {
            const src = ph.src, got = await findFaces(src);
            if (n !== ph.run || src !== ph.src) return;   // (another photo chosen meanwhile)
            ph.faces = got; ph.pick = 0;
          }
          if (n !== ph.run) return;
          if (!ph.faces.length) { ph.spec = null; set.innerHTML = ""; set.inert = false; drawFaces(); prog.textContent = "Couldn't find a face in that photo: none is clear enough. Try another where the face can be seen."; return; }
          ph.L = ph.faces[ph.pick].L;
          if (ph.qFor !== ph.L) { ph.qFor = ph.L; ph.q = await photoQuality({src: ph.src, L: ph.L}).catch(() => null); if (n !== ph.run) return; photosHtml(); }   // (Phase 4b: for the best-lit photo's colours)
          drawFaces();
          if (!ph.sexTouched && ph.sexFor !== ph.L) {   // (13 Dec 2026: Sex guessed from the face, until they choose it)
            ph.sexFor = ph.L;
            const g = await guessSex(ph.src, ph.L).catch(er => { console.warn("sex guess:", er); return null; });
            if (n !== ph.run) return;
            const sel = box.querySelector("#scPhSex");
            if (sel && g) { sel.value = g.sex; sel.title = "Guessed from the photo: change it if it's wrong"; }
          }
          const sex = box.querySelector("#scPhSex")?.value || ph.spec?.sex || "f", custom = await customLoad(sex, ph.age || "Adult"), lead = colourLead();
          const col = await photoColours(lead.src, lead.L, custom, {ref: lead.src === ph.src ? ph.ref : null, sex, age: ph.age});
          if (n !== ph.run) return;
          ph.codes = col.codes; ph.look = col.look; ph.lookHair = null; ph.hairGap = col.raw.hairGap; ph.leadSrc = lead.src; ph.leadL = lead.L; ph.leadName = lead.src === ph.src ? "" : lead.name || "another photo";
          ph.spec = {name: ph.spec?.name || ph.raw || "A photo Sim", sex, age: ph.age, fit: {}, tone: col.tone, eye: col.eye, brow: "combed", hair: col.hair, style: "", sname: "", outfit: "", oname: "", ...col.custom};
          if (!MAKEUP) await makeupTable();
          if (n !== ph.run) return;
          const lip = suggestLipstick(makeupColours(ph.src, ph.L), sex, ph.age, custom);   // (0.70: lipstick, when the photo clearly shows some)
          if (lip?.cmk) ph.spec.cmk = {...(ph.spec.cmk || {}), lipstick: lip.cmk}; else if (lip) ph.spec.makeup = {lipstick: lip};   // (Phase 4b: or a custom one)
          await beardOf(ph);   // (P2: facial hair in the photo's own outline, when the photo clearly shows some)
          if (n !== ph.run) return;
          if (beardAges(ph)) wearBeard(ph);
          if (!ACC) await accTable();
          const gl = await glassesFrom(ph.src, ph.L).catch(er => { console.warn("glasses:", er); return null; });   // (0.70c: offered once ticked)
          if (n !== ph.run) return;
          ph.glasses = gl; ph.glassesLike = null;
          if (gl) {   // (P3: which of the game's they're nearest)
            const like = await glassesLike(ph.src, ph.L, gl).catch(er => { console.warn("the glasses' look:", er); return null; });
            if (n !== ph.run) return;
            ph.glassesLike = like;
          }
          const ears = await earringsLike(ph.src, ph.L).catch(er => { console.warn("earrings:", er); return null; });   // (P5)
          if (n !== ph.run) return;
          ph.earringsLike = ears;
          if (ph.accOn) ph.spec.acc = accSeen(ph);
          if (PH.marksOn ?? PHOTO_MARKS) {   // (Phase 2, 2.5: skin marks, each listed with a tick box)
            const mk = await photoMarks(ph).catch(er => { console.warn("skin marks:", er); return []; });
            if (n !== ph.run) return;
            ph.marksLooked = true;
            if (mk.length) ph.spec.marks = mk; else delete ph.spec.marks;
          }
          ph.styles = null; ph.outfits = null;
          waitText(prog, "Fitting the game's face sliders…");
          await fitNow(n);
          if (n !== ph.run) return;
          // (0.63) then the likeness search, on a new photo only (moving How closely to follow the photo fits again
          // without it, which is how it's undone); the measuring runs choose their own tries
          if (PH.tries === undefined && PHOTO_AUTO_SEARCH) {
            waitText(prog, "Looking for a closer likeness…");
            const was = ph.spec.fit;
            ph.finding = true;   // (Find a closer likeness waits for this one)
            try {
              const fit = await closer(n, LIKENESS_TRIES, {...was}, (k, all) => { if (n === ph.run) waitText(prog, `Looking for a closer likeness: ${Math.round(100 * k / all)}%`); });
              if (n !== ph.run) return;
              if (ph.likeness && ph.likeness[1] > ph.likeness[0] && ph.spec.fit === was) ph.spec.fit = fit;
            } catch (e) { console.warn("photo Sim: the likeness search failed, the fit before it is kept", e); }
            finally { if (n === ph.run) ph.finding = false; }
          }
          {   // (the photo's brow colour, for Brows in the photo's colour; with PHOTO_BROW_PICK, the brows most like the photo's too)
            if (PH.browPick ?? PHOTO_BROW_PICK) waitText(prog, "Matching the brows…");
            const br = await photoBrow(ph).catch(er => { console.warn("brows:", er); return null; });
            if (n !== ph.run) return;
            ph.browRead = br;
            if (br?.brow && !ph.spec.cmk?.brows) ph.spec.brow = br.brow;
          }
          let lost = prev ? keepChoices(prev, ph.spec) : false;
          const now = [ph.pick || 0, ph.spec.sex, ph.spec.age || "Adult"].join(), turn = ph.madeFor && now !== ph.madeFor, back = turn ? ph.looks?.[now] : null;
          ph.madeFor = now; ph.whole = null; ph.anew = !!turn && !back;
          if (back) { backAs(back, ph.spec, other); lost = false; } else if (turn && (had?.style || had?.outfit) && (had.sex !== ph.spec.sex || (had.age || "Adult") !== (ph.spec.age || "Adult"))) lost = true;
          const turned = (ph.more || []).some(m => m.L && (m.kind === "side" || m.kind === "angled"));
          prog.textContent = (ph.faces.length > 1 ? `${ph.faces.length} faces found: choose another under Face, or click it on the photo. ` : ph.faces.people > 1 ? "Of the people in this photo, one face is clear enough to use: it's marked on the photo. " : "")
            + (col.grey && ph.age !== "Elder" && box.querySelector("#scPhAge") ? "The hair looks grey: choose Elder under Age for an older face and grey hair. " : "")
            + (back ? "Made again, with the hairstyle, clothes and choices they had before."
               : other ? "Made from this face, with nothing carried over from the other one. Choose that face again and its choices return."
               : lost ? "Made again. Their hairstyle, clothes, brows and make-up are chosen afresh for the new age or sex; change it back and yours return."
               : prev ? "Made again, with your choices kept."
               : turned ? "Made. Check their hair and clothes, then Save."   // (8.37, item 24: the next step said)
               : "Made. If you have a photo from the side, add it now. Then check their hair and clothes, and Save.");
          if (toneAskFor(ph, col)) prog.textContent += " Their skin is hard to tell in this light: choose the closer of the two shown.";
          settings(); show();
          if (PH.autoWear ?? (!PH.flat && PH.tries === undefined)) lookForWear();   // (D1, D2; not in the measuring runs, which press the buttons)
        } catch (e) {
          if (n === ph.run) { ph.spec = null; set.innerHTML = ""; set.inert = false; prog.textContent = couldnt("make the face", errWhy(e) || "the face model didn't start"); }   // (0.74: a half-made face can't be saved)
          console.warn("photo Sim:", e);
        } finally { if (ph.making === n) { ph.making = 0; set.inert = false; } }   // (a newer run keeps it till it ends)
      };
      const fin = box.querySelector("#scPhIn");
      box.querySelector("#scPhFile")?.addEventListener("click", () => fin.click());
      fin?.addEventListener("change", () => { const f = fin.files[0]; fin.value = ""; if (f) useFile(f); });
      // (Part 7) a photo dropped on its box
      const drop = box.querySelector("#scPhPhotoBox");
      if (drop && !edit) {
        drop.addEventListener("dragover", e => { if ([...(e.dataTransfer?.types || [])].includes("Files")) { e.preventDefault(); drop.classList.add("over"); } });
        drop.addEventListener("dragleave", () => drop.classList.remove("over"));
        drop.addEventListener("drop", e => { e.preventDefault(); drop.classList.remove("over"); const f = e.dataTransfer?.files?.[0]; if (f) useFile(f); });
      }
      if (!edit && PH.nextFile) { const f = PH.nextFile; PH.nextFile = null; setTimeout(() => box.isConnected && useFile(f)); }
      const useFile = async f => {
        if (f.size > 25e6) return photoWrong("it's bigger than 25 MB. Try a smaller one.");
        if (/\.(heic|heif)$/i.test(f.name) || /hei[cf]/i.test(f.type)) return photoWrong("HEIC photos (from iPhones) can't be opened here. Save it as a JPEG and try again.");
        let bmp;
        try { bmp = await createImageBitmap(f, {imageOrientation: "from-image"}); } catch { return photoWrong(Studio.badPicture(f)); }
        if (ph.id) { bmp.close?.(); return otherPerson(ph, f); }   // (2363)
        photoRight();
        const k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), cv = box.querySelector("#scPhPhoto"), src = document.createElement("canvas");
        src.width = cv.width = Math.round(bmp.width * k); src.height = cv.height = Math.round(bmp.height * k);
        src.getContext("2d").drawImage(bmp, 0, 0, src.width, src.height); bmp.close?.();
        ph.spec = nameAfter(ph.spec, ph.raw);
        ph.src = src; ph.cv = cv; ph.faces = null; ph.raw = f.name.replace(/\.[^.]+$/, "").slice(0, 60); ph.ref = null; ph.refPick = false; ph.markPick = null; ph.q = null;
        ph.chose = null; ph.choseFit = null; ph.hairFrom = ""; ph.looks = ph.madeFor = ph.whole = null; ph.more = [];   // (a new first photo: someone new, so nothing of theirs to keep, their other photos included)
        for (const k of ["Row", "Say"]) box.querySelector("#scPhKeep" + k).hidden = false;   // (0.49: a photo to keep, if they want)
        drawFaces(); photosHtml(); run();
      };
      // (13 Dec 2026) the other photos, listed under the first: a small picture of each, its angle (found from the face,
      // which they can change), and which photo the hairstyle and clothes are looked for in
      const moreBox = box.querySelector("#scPhMore");
      const photosHtml = () => {
        const more = ph.more || [];
        if (!ph.src) { moreBox.innerHTML = ""; return; }
        if (ph.hairFrom && !more.some(m => m.key === ph.hairFrom && m.L)) ph.hairFrom = "";
        // (662) the first photo's own note, worked out all along but never shown
        const own = ph.qFor === ph.L && ph.q?.why?.length ? ph.q.why.join(", ").replace(/^./, c => c.toUpperCase()) : "";
        moreBox.innerHTML = (own ? `<p class="hint" id="scPhQ">${own}. A photo without that may give a closer likeness.${ph.q.why.includes("dim") ? " Skin tone and hair colour are hard to tell in dim light, so check them." : ""}</p>` : "") + `<div class="sc-phmore"><p class="sc-phmore-h">Other angles</p>`
          + more.map(m => `<div class="sc-phmcard"><canvas data-ph-thumb="${m.key}" width="64" height="64" aria-hidden="true"></canvas><div>`
            + `<label class="sc-field"><span>${esc(m.name || "Photo")}</span><select data-ph-kind="${m.key}" title="Which way the face is turned">${ANGLE_KINDS.map(([k, t]) => `<option value="${k}"${k === m.kind ? " selected" : ""}${k !== "back" && !m.L ? " disabled" : ""}>${t}</option>`).join("")}</select></label>`
            + (m.L ? "" : `<small class="hint">No face found, so it's kept but not used.</small>`)
            + (m.q?.why?.length ? `<small class="hint">${m.q.why.join(", ").replace(/^./, c => c.toUpperCase())}: ${leftOut(m) ? "not used for the face" : "may help less"}.</small>` : "")
            + `</div><button type="button" class="x" data-ph-mrm="${m.key}" aria-label="Remove this photo" title="Remove this photo">×</button></div>`).join("")
          + (more.length < 5 ? `<button type="button" class="btn small" id="scPhMoreAdd" title="Side and angled photos help with the nose, chin and brow">Add photos from other angles…</button>` : "")
          + `<input type="file" id="scPhMoreIn" accept="image/png, image/jpeg, image/webp, .jpg, .jpeg, .png, .webp" multiple hidden>`
          + (more.some(m => m.L) ? field("Hair and clothes from", `<select id="scPhHairFrom"><option value="">The first photo</option>${more.filter(m => m.L).map(m => `<option value="${m.key}"${m.key === ph.hairFrom ? " selected" : ""}>${esc(m.name || "Photo")}</option>`).join("")}</select>`) : "")
          + (more.some(m => m.kind === "side" || m.kind === "angled") ? ""   // (13 Dec 2026: turned photos helped on real faces; another face-on one didn't, STAGE_LEDGER)
            : more.length ? `<p class="hint">A photo from the side or at an angle would help more than another face-on one.</p>`
            : `<p class="hint"><strong>Add a photo from the side</strong> if you have one: a face-on photo shows little of the nose, chin and brow. Different light or clothes are fine.</p>`)
          + `</div>`;
        for (const m of more) {
          const c = moreBox.querySelector(`[data-ph-thumb="${m.key}"]`), g = c?.getContext("2d");
          if (!g) continue;
          const k = Math.max(64 / m.src.width, 64 / m.src.height);
          g.drawImage(m.src, (64 - m.src.width * k) / 2, (64 - m.src.height * k) / 2, m.src.width * k, m.src.height * k);
        }
      };
      moreBox.addEventListener("click", e => {
        if (e.target.closest("#scPhMoreAdd")) return moreBox.querySelector("#scPhMoreIn")?.click();
        const rm = e.target.closest("[data-ph-mrm]")?.dataset.phMrm;
        if (rm) { ph.more = (ph.more || []).filter(m => m.key !== rm); photosHtml(); refit(); }
      });
      moreBox.addEventListener("change", e => {
        if (e.target.id === "scPhMoreIn") { const f = [...(e.target.files || [])]; e.target.value = ""; if (f.length) addMore(f); return; }
        if (e.target.id === "scPhHairFrom") { stopLooking(); ph.hairFrom = e.target.value; ph.styles = null; ph.outfits = null; if (ph.spec) settings(); return; }
        const k = e.target.dataset.phKind, m = k && (ph.more || []).find(x => x.key === k);
        if (m) { m.kind = e.target.value; m.yaw = yawAs(m.kind, m.read); photosHtml(); moreBox.querySelector(`[data-ph-kind="${k}"]`)?.focus(); refit(); }   // (its note goes by the angle)
      });
      // (13 Dec 2026) more photos of the same person, from other angles: each one's face found and its angle read
      // (face on, angled or side; no face: the back of the head), then the face made again from all of them
      const ANGLE_KINDS = [["front", "Face on"], ["angled", "Angled"], ["side", "Side"], ["back", "Back"]];
      const kindOf = yaw => Math.abs(yaw) < 0.26 ? "front" : Math.abs(yaw) < 0.87 ? "angled" : "side";   // (15 and 50 degrees)
      // (666) the turn a photo is read at: the face's own where it agrees with the angle they chose, else that angle's usual
      // one, the same way round (only Back made a difference before: the choice was kept, but the reading was used)
      const yawAs = (kind, read) => !read || kind === "back" || kind === kindOf(read) ? read || 0 : Math.sign(read) * {front: 0, angled: 0.56, side: 1.2}[kind];
      // (13 Dec 2026) how good another photo is for the face: its face's brightness (mean luma of the face's points,
      // 0-255), sharpness (the face crop's edge strength against its size), size (eye span in pixels) and expression
      // (the largest smile or open mouth from its blend shapes). Shown on its card.
      // (1316) too bright: more than this much of the face is pure white. None of 374 FairFace photos passes 0.06, 89 do made twice as bright
      const PHOTO_WHITE = 0.2;
      const PHOTO_DIM = 70, PHOTO_BLUR = 6, PHOTO_SMALL = 40, PHOTO_SMILE = 0.45, PHOTO_LOP = 0.75, PHOTO_TILT = 0.35;   // (0.35 is 20 degrees; both set by eye on the 34 sample portraits, 24 Dec)
      const photoQuality = async m => {
        if (!m.L) return null;
        const W = m.src.width, H = m.src.height, g = m.src.getContext("2d"), px = g.getImageData(0, 0, W, H).data;
        const at = (x, y) => { const o = 4 * (Math.min(H - 1, Math.max(0, y | 0)) * W + Math.min(W - 1, Math.max(0, x | 0))); return 0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2]; };
        const pts = m.L.slice(0, 468), light = pts.reduce((t, q) => t + at(q.x * W, q.y * H), 0) / pts.length;
        const span = Math.hypot((m.L[263].x - m.L[33].x) * W, (m.L[263].y - m.L[33].y) * H);
        const xs = pts.map(q => q.x * W), ys = pts.map(q => q.y * H), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
        const step = Math.max(1, (x1 - x0) / 96);   // (the face at about 96 across, so a big photo isn't counted sharper)
        let e = 0, k = 0;
        for (let y = y0 + step; y < y1 - step; y += step) for (let x = x0 + step; x < x1 - step; x += step) {
          e += Math.abs(4 * at(x, y) - at(x - step, y) - at(x + step, y) - at(x, y - step) - at(x, y + step)); k++;
        }
        const sharp = k ? e / k : 0, bs = await photoShapes(m).catch(() => null);
        const smile = bs ? Math.max(bs.mouthSmileLeft || 0, bs.mouthSmileRight || 0, bs.jawOpen || 0) : 0;
        // (662) the head tilted up, down or to one side (the chin and forehead's places), and one cheek much brighter than the other
        const v = (a, b) => [(m.L[b].x - m.L[a].x) * W, (m.L[b].y - m.L[a].y) * H, (m.L[b].z - m.L[a].z) * W], face = v(10, 152), eyes = v(33, 263), yaw = Math.abs(faceYaw(m.L));
        const nod = Math.abs(Math.atan2(face[2], Math.hypot(face[0], face[1]))), roll = Math.abs(Math.atan2(eyes[1], Math.abs(eyes[0]))), side = ids => ids.reduce((t, i) => t + at(m.L[i].x * W, m.L[i].y * H), 0) / ids.length;
        const cheeks = [side([50, 205, 187, 147, 104, 69]), side([280, 425, 411, 376, 333, 299])], lop = Math.abs(cheeks[0] - cheeks[1]) / Math.max(1, (cheeks[0] + cheeks[1]) / 2);
        const why = [light < PHOTO_DIM && "dim", pts.filter(q => at(q.x * W, q.y * H) >= 250).length > PHOTO_WHITE * pts.length && "too bright", yaw < 0.5 && lop > PHOTO_LOP && "lit from one side", yaw < 0.9 && (nod > PHOTO_TILT || roll > PHOTO_TILT) && "the head is tilted", sharp < PHOTO_BLUR && "blurred", span < PHOTO_SMALL && "the face is small", smile > PHOTO_SMILE && "smiling or talking"].filter(Boolean);
        return {light: +light.toFixed(1), sharp: +sharp.toFixed(2), span: +span.toFixed(1), smile: +smile.toFixed(3), lop: +lop.toFixed(2), nod: +nod.toFixed(2), roll: +roll.toFixed(2), why};
      };
      const addMore = async files => {
        const room = 5 - (ph.more || []).length - ph.unread.length, over = files.length - room;   // (1514: those still on their way count)
        if (room <= 0) return toast("Five more photos at most: remove one first.");
        if (over > 0) toast(`Five more photos at most, so ${over === 1 ? "the last one isn't" : `the last ${over} aren't`} added.`, false, 8000, {one: "photos"});
        let added = 0;
        for (const f of [...files].slice(0, room)) {
          if (f.size > 25e6 || /\.(heic|heif)$/i.test(f.name) || /hei[cf]/i.test(f.type)) { toast(`Couldn't use ${f.name}: try a JPEG or PNG under 25 MB.`, true); continue; }
          let bmp;
          try { bmp = await createImageBitmap(f, {imageOrientation: "from-image"}); } catch { toast(`Couldn't open ${f.name}: ${Studio.badPicture(f)}`, true); continue; }
          const k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), src = document.createElement("canvas");
          src.width = Math.round(bmp.width * k); src.height = Math.round(bmp.height * k);
          src.getContext("2d").drawImage(bmp, 0, 0, src.width, src.height); bmp.close?.();
          let L = null;
          try { L = (await findFaces(src))[0]?.L || null; } catch (e) { console.warn("photo Sim: another photo's face couldn't be looked for", e); }
          const yaw = L ? faceYaw(L) : 0;
          const m = {key: `m${++ph.moreN}`, src, name: f.name.replace(/\.[^.]+$/, "").slice(0, 60), L, yaw, read: yaw, kind: L ? kindOf(yaw) : "back", blob: f};
          m.q = await photoQuality(m).catch(() => null);
          (ph.more ||= []).push(m);
          added++;
        }
        if (!added) return;
        photosHtml();
        refit();
      };
      const refit = async () => {
        if (!ph.cv) return;
        // (629: a saved Sim's hairstyle and clothes count as chosen: a side photo added later used to put the game's back.
        // 1293: and everything else they were saved with but their face: a new reading of their colours changed them unasked.
        // Check for closer matches still offers it)
        if (ph.id && ph.spec) for (const k of Object.keys(KEYS)) if (!["style", "outfit"].includes(k) || ph.spec[k]) (ph.chose ??= new Set()).add(k);
        return run();
      };
      // (8.37, item 24) the player's own choices in the window, by the setting they changed, kept when the face is made
      // again (a side photo added, Age or Sex changed). Colours are kept always; a hairstyle, clothes, brows, make-up and
      // moved sliders only for the same age and sex, as the game has them per age and sex. True when some were let go.
      const CHOICE = [[/^scPhTone$/, "tone"], [/^scPhEye$/, "eye"], [/^scPhHair$/, "hair"], [/^scPhBrow$/, "brow"], [/^scPh(Beard$|Fh|Solid)/, "beard"],
        [/^scPhAcc|^scPhLens($|-)/, "acc"], [/^scPhMk-/, "makeup"], [/^scPh(Mark-|Ue)/, "marks"], [/^scPhAge(On|L)$/, "agel"], [/^scPhBody$/, "body"],
        [/^scPhOutfit$/, "outfit"], [/^scPhStyle$/, "style"]];
      const chosen = g => { (ph.chose ??= new Set()).add(g); };   // (2384: one made by a button, a click on their face or a drag: it was forgotten when the face was made again)
      const choiceOf = id => CHOICE.find(([re]) => re.test(id))?.[1] || "";
      const SAME_LOOK = new Set(["brow", "beard", "makeup", "outfit", "style", "wears"]);
      const KEYS = {wears: ["wears"], tone: ["tone", "skin"], eye: ["eye", "eyeg"], hair: ["hair", "hairg"], brow: ["brow"], beard: ["beard", "fhair", "solid"], acc: ["acc", "macc", "lens"],
                    makeup: ["makeup"], marks: ["marks"], agel: ["agel"], body: ["body"], outfit: ["outfit", "oname", "bottom", "bname"], style: ["style", "sname"]};
      const CMK = {brow: ["brows"], beard: ["beard", "stubble"]};
      function keepLook(g, prev, sp) {
        for (const k of KEYS[g] || []) { if (prev[k] === undefined) delete sp[k]; else sp[k] = prev[k]; }
        if (g === "outfit" && prev.bottom && LOW_FOUND.get(prev) === prev.bottom) LOW_FOUND.set(sp, prev.bottom);   // (1451)
        const cm = g === "makeup" ? Object.keys(prev.cmk || {}).filter(k => !["brows", "beard", "stubble"].includes(k)) : CMK[g] || [];
        if (!cm.length && g !== "makeup") return;
        const m = {...(sp.cmk || {})};
        for (const k of g === "makeup" ? Object.keys(m).filter(k => !["brows", "beard", "stubble"].includes(k)) : cm) delete m[k];
        for (const k of cm) if (prev.cmk?.[k]) m[k] = prev.cmk[k];
        if (Object.keys(m).length) sp.cmk = m; else delete sp.cmk;
      }
      // (1272) an age or sex they've been at before: what goes with it as it was then, theirs or found
      function backAs(was, sp, all = false) {
        for (const g of all ? Object.keys(KEYS) : SAME_LOOK) if (was.chose.has(g) || (g === "style" || g === "outfit") && was.sp[g]) { keepLook(g, was.sp, sp); if (was.chose.has(g)) (ph.chose ??= new Set()).add(g); }
        if (was.fit.size) { sp.fit = {...sp.fit, ...Object.fromEntries([...was.fit].filter(k => was.sp.fit?.[k] !== undefined).map(k => [k, was.sp.fit[k]]))}; ph.choseFit = new Set(was.fit); }
      }
      function keepChoices(prev, sp) {
        const same = prev.sex === sp.sex && (prev.age || "Adult") === (sp.age || "Adult");
        let lost = false;
        for (const g of ph.chose || []) {
          if (SAME_LOOK.has(g) && !same) { lost = true; continue; }
          keepLook(g, prev, sp);
        }
        if (ph.choseFit?.size) {
          if (same) sp.fit = {...sp.fit, ...Object.fromEntries([...ph.choseFit].filter(k => prev.fit?.[k] !== undefined).map(k => [k, prev.fit[k]]))};
          else lost = true;
        }
        if (!same) { for (const g of SAME_LOOK) ph.chose?.delete(g); ph.choseFit = null; }
        return lost;
      }
      // (8.37, item 24) Save is the main button until they're saved; then Put in the game is
      function mainBtn() {
        const saved = !!ph.id && !photoUnsaved(ph);
        box.querySelector("#scPhSave")?.classList.toggle("primary", !saved);
        box.querySelector("#scPhGameGo")?.classList.toggle("primary", saved);
      }
      // the photo the hairstyle and clothes are looked for in: the first, or the one chosen under Hair and clothes from
      // (its own face; what the pickers keep, such as the hair's outline, kept on ph as before)
      const hairPh = () => {
        const m = ph.hairFrom && (ph.more || []).find(x => x.key === ph.hairFrom && x.L);
        if (!m) return ph;
        return new Proxy(ph, {get: (o, k) => k === "src" ? m.src : k === "L" ? m.L : k === "faces" ? [{L: m.L}] : k === "pick" ? 0 : o[k], set: (o, k, v) => { o[k] = v; return true; }});
      };
      // (D1, D2) after a photo is read, its hairstyle and clothes are looked for by themselves, with a bar of their own,
      // and put on when nobody has chosen, saved or tried on any meanwhile (else they're only listed). The clothes only
      // when the photo shows their body from the shoulders to the hips: a head-and-shoulders photo says too little.
      const lookBox = box.querySelector("#scPhLook"), lookSay = t => { lookBox.hidden = !t; lookBox.textContent = t; };
      function stopLooking() { ph.looking = null; lookSay(""); }
      // one part of Hair and clothes drawn again, so a slider or name in use stays as it is; it waits for a menu that's open or a box being
      // typed in (2334: not for one that only has the focus, as a step's first menu gets: what was found wasn't shown until a click elsewhere).
      // own: the menu in use asked for it, so it waits till they leave it: the one they moved off is still there to go back to
      const inUse = (a, own) => { if (a.matches("select")) { try { return own || a.matches(":open"); } catch (e) { return true; } } return !a.closest("button, a, summary, [type=checkbox], [type=radio]"); };
      const held = new Map(), redoBox = (id, own = false) => {
        const el = set.querySelector("#" + id), sp = ph.spec, on = el?.contains(document.activeElement) ? document.activeElement : null;
        if (!el || !sp) return;
        if (on && inUse(on, own)) {
          if (!held.has(id)) { const later = setInterval(() => { const a = document.activeElement; if (box.isConnected && set.querySelector("#" + id)?.contains(a) && inUse(a, held.get(id))) return; clearInterval(later); held.delete(id); if (box.isConnected) redoBox(id); }, 150); }
          held.set(id, own && held.get(id) !== false);
          return;
        }
        const mark = on && [...on.attributes].find(a => a.name.startsWith("data-")), same = on && (on.id ? "#" + CSS.escape(on.id) : mark ? `[${mark.name}="${CSS.escape(mark.value)}"]` : "button");
        const back = now => { if (!on) return; const to = now?.querySelector(same); (to && !to.disabled ? to : now?.querySelector("button:not(:disabled)"))?.focus({preventScroll: true}); };   // (2224: the keyboard's place kept, or the next button there)
        if (id === "scPhGameBox") {   // (only when it says something else, and its "more" stays open)
          const now = document.createElement("template"), more = [...el.querySelectorAll("details")].map(d => d.open);
          now.innerHTML = photoGameHtml(ph);
          now.content.querySelectorAll("details").forEach((d, i) => { d.open = !!more[i]; });
          if (now.innerHTML !== el.outerHTML) { el.replaceWith(now.content); back(set.querySelector("#" + id)); }
          return;
        }
        el.outerHTML = id === "scPhHairBox" ? hairStyleHtml(sp) : outfitHtml(sp);
        back(set.querySelector("#" + id));
        mainBtn(); steps();
      };
      PH.redo = redoBox;   // (for the page checks)
      async function lookForWear() {
        const me = ph.looking = {}, src = ph.src, sp = ph.spec, from = ph.hairFrom || "";
        const still = () => ph.looking === me && ph.src === src && ph.spec === sp && (ph.hairFrom || "") === from && box.isConnected;
        const over = {over: true}, bar = (pct, text) => { if (!still()) throw over; lookBox.hidden = false; lookBox.innerHTML = progHtml(pct, text); };
        const free = (k, field_) => !ph.chose?.has(k) && (!ph.id || ph.anew) && !sp[field_] && !PH.onlineEnd;   // (theirs to change still)
        const said = {on: [], listed: [], no: []};
        try {
          try {
            bar(null, "Looking for their hairstyle");
            ph.hairAge = ph.age || "Adult";
            const hs = await closestHair(hairPh(), await headMap(sp.sex, ph.hairAge), pct => bar(pct, "Looking for their hairstyle"));
            if (!still()) return;
            ph.styles = ordinaryFirst(hs.slice(0, 5));
            if (!hs.length) said.no.push("hairstyle");
            else if (free("style", "style")) {
              sp.style = ph.styles[0][0]; sp.sname = ph.styles[0][1].slice(0, 120);
              if (!still()) return;
              said.on.push("hairstyle"); show();
            } else said.listed.push("hairstyle");
            redoBox("scPhHairBox");
          } catch (er) { if (er === over || !still()) return; console.warn("hairstyles:", er); said.no.push("hairstyle"); }
          try {
            bar(null, "Looking for their clothes");
            const os = await closestOutfits(hairPh(), pct => bar(pct, "Looking for their clothes (slower the first time)"), "", true, !!ph.byShape);
            if (!still()) return;
            if (!os) said.unseen = true;
            else {
              ph.outfits = os.slice(0, 5);
              if (!os.length) said.no.push("clothes");
              else if (free("outfit", "outfit")) { wearFound(sp, os[0][0], os[0][1], os[0][4], os[0][5]); said.on.push("clothes"); show(); }
              else said.listed.push("clothes");
              redoBox("scPhClothesBox");
            }
          } catch (er) { if (er === over || !still()) return; console.warn("outfits:", er); said.no.push("clothes"); }
          const and = l => l.join(" and ");
          lookSay([said.on.length ? `The closest ${and(said.on)} ${said.on.length > 1 || said.on[0] === "clothes" ? "are" : "is"} on them; others are under Hair and clothes.` : "",
            said.listed.length ? `The closest ${and(said.listed)} ${said.listed.length > 1 || said.listed[0] === "clothes" ? "are" : "is"} listed under Hair and clothes${said.listed.every(k => k === "clothes" ? sp.outfit || ph.chose?.has("outfit") : sp.style || ph.chose?.has("style")) ? ", and yours kept" : ""}.` : "",
            said.unseen ? "The photo doesn't show enough of their clothes to match, so choose some under Hair and clothes." : "",
            said.no.length ? `Couldn't find their ${and(said.no)} in the photo. Choose under Hair and clothes.` : ""].filter(Boolean).join(" "));
        } finally { if (ph.looking === me) ph.looking = null; }
      }
      // (O2) any installed top, bottom or full outfit for them, in the panel Find online uses
      const wardHost = box.querySelector("#scPhOnline");
      function closeWard() { if (wardHost.dataset.ward) { delete wardHost.dataset.ward; wardHost.hidden = true; wardHost.innerHTML = ""; } }
      function chooseClothes() {
        PH.onlineEnd?.(); PH.onlineEnd = PH.onlineUnkept = null;   // (an online try ends as its own Close does)
        wardHost.dataset.ward = "1"; wardHost.hidden = false;
        wardHost.innerHTML = `<div class="sc-dlg-head"><h4>Clothes</h4><button type="button" class="x" id="scPhWardShut" aria-label="Close">×</button></div><div id="scPhWard"></div>`;
        wardHost.querySelector("#scPhWardShut").onclick = () => { closeWard(); set.querySelector("#scPhWardOpen")?.focus({preventScroll: true}); };
        wardrobePanel(wardHost.querySelector("#scPhWard"), {
          age: ph.age || "Adult", sex: ph.spec.sex, kinds: ["top", "bottom", "full"], byWear: wornFor(ph) || "everyday", own: "The game's choice", wears: () => !!ph.spec?.outfit,
          wear: () => { const {outfit, oname, bottom, bname} = ph.spec; return outfit ? {outfit, oname, ...(bottom ? {bottom, bname} : {})} : {}; }, body: () => ph.body,
          put: async w => {
            const sp = ph.spec;
            (ph.chose ??= new Set()).add("outfit");
            sp.outfit = w?.outfit || ""; sp.oname = w?.oname || "";
            if (w?.bottom) { sp.bottom = w.bottom; sp.bname = w.bname; } else { delete sp.bottom; delete sp.bname; }
            setView("body"); redoBox("scPhClothesBox"); await show();
          }, ...occWard(ph, {show, mainBtn})});
        wardHost.scrollIntoView({block: "nearest", behavior: smooth()});
      }
      ph.redraw3 = () => box.isConnected ? show() : null;
      occWire(ph, set, {redo: () => redoBox("scPhClothesBox"), view: setView, show, shut: closeWard, mainBtn});   // (N3)
      tintWire(ph, set, () => { if (box.isConnected) redoBox("scPhClothesBox"); }, text => { prog.textContent = text; mainBtn(); steps(); });   // (P1)
      box.querySelector("#scPhSex")?.addEventListener("change", e => { ph.sexTouched = true; e.target.title = ""; run(); });
      if (!MAKEUP) makeupTable().then(() => { if (MAKEUP && ph.spec && box.isConnected) settings(); });
      if (!ACC) accTable().then(() => { if (ACC && ph.spec && box.isConnected) settings(); });   // (0.70c: the glasses and jewellery menus)   // (0.70: the make-up menus, once their list is in)
      box.querySelector("#scPhAge")?.addEventListener("change", e => { ph.age = PHOTO_AGES.includes(e.target.value) ? e.target.value : "Adult"; if (ph.game) ph.game.age = ""; run(); });
      // (the photo with each face found boxed and numbered; a click on another face uses that one)
      const drawFaces = () => {
        const cv = ph.cv, g = cv?.getContext("2d");
        if (!g || !ph.src) return;
        g.drawImage(ph.src, 0, 0);
        if (!ph.faces || ph.faces.length < 2 && !(ph.faces.people > 1)) return;
        ph.faces.forEach((fc, k) => {
          const [x0, y0, x1, y1] = fc.box.map((c, j) => c * (j % 2 ? cv.height : cv.width));
          g.lineWidth = Math.max(2, cv.width / 300); g.strokeStyle = k === ph.pick ? "#4fc3f7" : "rgba(255,255,255,0.8)";
          g.strokeRect(x0, y0, x1 - x0, y1 - y0);
          g.font = `bold ${Math.max(14, cv.width / 40)}px system-ui, sans-serif`; g.fillStyle = g.strokeStyle; if (ph.faces.length > 1) g.fillText(String(k + 1), x0 + 4, y0 - 6);
        });
      };
      box.querySelector("#scPhPhoto")?.addEventListener("click", e => {
        const cv = ph.cv, r = cv.getBoundingClientRect(), sc = Math.min(r.width / cv.width, r.height / cv.height);
        const x = (e.clientX - r.left - (r.width - cv.width * sc) / 2) / (cv.width * sc), y = (e.clientY - r.top - (r.height - cv.height * sc) / 2) / (cv.height * sc);
        if (ph.markPick && ph.src && ph.L && ph.spec && x >= 0 && y >= 0 && x <= 1 && y <= 1) {   // (Phase 4b, item 11: a mark where they clicked)
          const kind = ph.markPick, sp = ph.spec;
          ph.markPick = null;
          photoMarkAt(ph, kind, x, y).then(m => {
            if (ph.spec !== sp) return;
            if (!m) { settings(); return toast("Couldn't add a mark there: it isn't on the face. Click on the face's skin.", true); }
            sp.marks = [...(sp.marks || []), m].slice(0, 40); chosen("marks"); show(); settings();
          }, er => { console.warn("add a mark:", er); settings(); toast(couldnt("add the mark", er), true); });
          return;
        }
        if (ph.refPick && ph.src && x >= 0 && y >= 0 && x <= 1 && y <= 1) {   // (Phase 4b, item 21: the white or grey they clicked, a small patch's mean)
          const R = Math.max(2, Math.round(ph.src.width / 200)), px = ph.src.getContext("2d").getImageData(Math.max(0, Math.round(x * ph.src.width) - R), Math.max(0, Math.round(y * ph.src.height) - R), 2 * R + 1, 2 * R + 1).data, m = [0, 0, 0];
          for (let i = 0; i < px.length; i += 4) for (let c = 0; c < 3; c++) m[c] += px[i + c] / 255 / (px.length / 4);
          ph.refPick = false;
          if (Math.max(...m) < 0.08) { settings(); return toast("Couldn't use that spot: it's too dark. Click something lighter.", true); }
          ph.ref = m; recolour();
          return;
        }
        if (!ph.faces || ph.faces.length < 2) return;
        const k = ph.faces.findIndex(fc => x >= fc.box[0] && x <= fc.box[2] && y >= fc.box[1] && y <= fc.box[3]);
        if (k < 0 || k === ph.pick) return;
        faceTaken(ph, k, run);
      });
      // (Phase 4b) the colours read again, as a white point is clicked or forgotten: skin, eyes and hair only
      const recolour = async () => {
        const sp = ph.spec;
        if (!sp || !ph.L) return settings();
        try {
          const custom = await customLoad(sp.sex, ph.age || "Adult"), col = await photoColours(ph.src, ph.L, custom, {ref: ph.ref, sex: sp.sex, age: ph.age});
          if (ph.spec !== sp) return;
          ph.codes = col.codes; ph.look = {...col.look, ...(ph.look?.hair ? {hair: ph.look.hair} : {})}; ph.hairGap = col.raw.hairGap; ph.leadSrc = ph.src; ph.leadL = ph.L; ph.leadName = "";
          const was = {tone: sp.tone, skin: sp.skin};
          for (const k of ["skin", "eyeg", "hairg"]) delete sp[k];
          Object.assign(sp, {tone: col.tone, eye: col.eye, hair: col.hair}, col.custom);
          if (ph.chose?.has("tone")) { sp.tone = was.tone; if (was.skin) sp.skin = was.skin; else delete sp.skin; }   // (9.13: a skin tone chosen by hand stays)
          toneAskFor(ph, col); settings(); show();
        } catch (er) { console.warn("photo colours:", er); toast(couldnt("read the colours again", errWhy(er) || "the photo couldn't be read"), true); }
      };
      // (Phase 4b, item 22) the photo the colours are read from: the best lit of those showing the face (see colourLead)
      const colourLead = () => {
        if (ph.ref || !(PH.colourLead ?? PHOTO_COLOUR_LEAD)) return {src: ph.src, L: ph.L};
        const all = [{src: ph.src, L: ph.L, q: ph.q}, ...(ph.more || []).filter(m => m.L && m.kind !== "back")];
        return all.reduce((b, m) => leadScore(m.q) > leadScore(b.q) + LEAD_MARGIN ? m : b);
      };
      lensDrag(set, ph, () => { chosen("acc"); show(); });   // (P8: the shape of their glasses)
      solidDrag(set, ph, () => { chosen("beard"); show(); });   // (P9: and of their solid beard)
      set.addEventListener("click", e => {   // (9.13: the closer of two skin tones)
        const got = toneAskClick(e, ph);
        if (!got) return;
        chosen("tone"); prog.textContent = `Skin set to ${got}. You can change it under Colours.`;
        settings(); show(); set.querySelector(ph.tab === "col" ? "#scPhTone" : `#scPhTab-${ph.tab}`)?.focus();
      });
      set.addEventListener("click", e => {   // (Phase 4b: the white point)
        if (e.target.closest("#scPhRef")) { ph.refPick = true; settings(); return; }
        if (e.target.closest("#scPhRefNo")) { ph.refPick = false; settings(); return; }
        if (e.target.closest("#scPhRefOff")) { ph.ref = null; recolour(); }
      });
      set.addEventListener("click", e => {   // (13 Dec 2026: the settings' tabs)
        const t = e.target.closest("[data-ph-tab]")?.dataset.phTab;
        if (t && t !== ph.tab) { ph.tab = t; settings(); set.querySelector(`#scPhTab-${t}`)?.focus(); }
      });
      set.addEventListener("keydown", e => {
        const t = e.target.closest?.("[data-ph-tab]");
        if (!t || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
        const all = [...set.querySelectorAll("[data-ph-tab]")], i = all.indexOf(t), nx = all[(i + (e.key === "ArrowRight" ? 1 : all.length - 1)) % all.length];
        e.preventDefault(); nx?.click();
      });
      set.addEventListener("input", e => {
        const t = e.target;
        if (t.dataset.phSlider) { ph.spec.fit = {...ph.spec.fit, [t.dataset.phSlider]: +t.value / 100}; (ph.choseFit ??= new Set()).add(t.dataset.phSlider); later(); mainBtn(); }   // (a new object: a likeness search running meanwhile sees it changed)
      });
      set.addEventListener("change", async e => {
        const t = e.target, sp = ph.spec;
        const grp = choiceOf(t.id || "");
        if (grp) (ph.chose ??= new Set()).add(grp);
        queueMicrotask(mainBtn);
        if (t.id === "scPhGameAge" && ph.game) { ph.game.age = PHOTO_AGES.includes(t.value) ? t.value : "Adult"; if (!ph.game.busy) ph.game.msg = /sc-err/.test(ph.game.msg) ? "" : ph.game.saved && ph.game.msg === ph.game.saved[0] ? ph.game.saved[1] : ph.game.msg; return settings(); }   // (0.73b: the steps name the age. 1060: what was said of another age goes, the rest stays)
        if (t.id === "scPhName") sp.name = t.value.trim().slice(0, 60) || blankName(ph);
        const cuNow = customNow(sp.sex, ph.age || "Adult"), cid = t.value?.startsWith?.("c:") ? t.value.slice(2) : "";
        const setCmk = (k, v, also = []) => { const m = {...(sp.cmk || {})}; for (const x of [k, ...also]) delete m[x]; if (v) m[k] = v; if (Object.keys(m).length) sp.cmk = m; else delete sp.cmk; };
        if (t.id === "scPhTone") { if (cid) { sp.skin = cid; sp.tone = cuNow?.skin?.find(x => x.id === cid)?.tone || sp.tone; } else { delete sp.skin; sp.tone = +t.value; } if (ph.toneAsk) { ph.toneAsk = null; settings(); } show(); }
        if (t.id === "scPhEye") { if (cid) { sp.eyeg = cid; sp.eye = cuNow?.eye?.find(x => x.id === cid)?.eye || sp.eye; } else { delete sp.eyeg; sp.eye = t.value; } show(); }
        if (t.id === "scPhHair") {
          if (cid) { sp.hairg = cid; sp.hair = cuNow?.hair?.find(x => x.id === cid)?.hair || sp.hair; } else { delete sp.hairg; sp.hair = t.value; }   // (a custom colour: its hairstyles' nearest game colour for the style below)
          const at = (ph.styles || []).findIndex(x => x[0] === sp.style || x[4]?.some(c => c[0] === sp.style));   // (0.48: the style in that colour, if it comes in it)
          if (ph.styles) ph.styles = ph.styles.map(x => x[4]?.length ? [...hairIn(x[4], hairWant(ph), sp.hairg).slice(0, 3), ...x.slice(3)] : x);   // (every style in the list, or the next one chosen was in the old colour)
          if (at >= 0) { sp.style = ph.styles[at][0]; sp.sname = ph.styles[at][1].slice(0, 120); settings(); }
          else if (sp.style) {   // (B: a photo Sim being changed has no list of styles; their own style is looked up in the new colour)
            const want = sp.hair, style = sp.style, own = sp.hairg;
            try {
              const got = await api(`/api/studio/photo/haircolours.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(ph.age || "Adult")}&sex=${sp.sex}&key=${encodeURIComponent(style)}`);
              if (got?.error) throw new Error(got.error);
              wearLabels(got);
              const [k, nm] = got.items?.length ? hairIn(got.items.map(([key, name, file, colour, tone]) => [key, name, file, colour, "", tone || ""]), /^Elder/.test(ph.age || "") ? "grey" : want, own) : [];
              if (k && ph.spec === sp && sp.hair === want && sp.hairg === own && sp.style === style) { sp.style = k; sp.sname = nm.slice(0, 120); settings(); }
            } catch (er) { prog.textContent = `Couldn't find their hairstyle in that colour: ${stopped(why(er, "the tracker didn't answer"))} Choose the hairstyle again.`; }
          }
          show();
        }
        if (t.id === "scPhBrow") { if (cid) setCmk("brows", cid); else { setCmk("brows", ""); sp.brow = t.value; } show(); }
        if (t.id === "scPhWide") { setWide(t.checked); settings(); }   // (N4)
        if (beardChange(ph, t)) { settings(); show(); }
        if (solidSlide(ph, t)) show();   // (P9)
        if (t.id === "scPhBeard") {
          if (sp.fhair) ph.fhKept = [sp.fhair, sp.beard];   // (chosen again in this window, it's as they had it)
          delete sp.fhair;
          if (sp.solid) ph.solidKept = sp.solid;
          delete sp.solid;
          if (t.value === "solid") { setCmk("beard", "", ["stubble"]); takeSolid(ph, sp); }
          else if (t.value === "photo") { setCmk("beard", "", ["stubble"]); wearBeard(ph, sp, true); }
          else if (cid) setCmk(cuNow?.makeup?.stubble?.some(x => x.id === cid) ? "stubble" : "beard", cid, ["beard", "stubble"]);
          else { setCmk("beard", "", ["stubble"]); sp.beard = t.value; }
          settings(); show();
        }
        if (t.id === "scPhSims") {   // (0.71: the face made again from what's distinct about them, at the Sims-style strength or not)
          const was = ph.sims;
          ph.sims = t.checked;
          try {
            // (0.74: the kept distinct face only while the face is still as it was carried across; moved sliders or a
            // closer likeness are worked back from the face as it is now, so they aren't lost)
            const base = ph.distinctFit && sp.fit === ph.carriedFit ? ph.distinctFit : await uncarry(sp.fit, sp.sex, was ? SIMS_STYLE : null);
            sp.fit = await carryAcross(base, sp.sex, ph.sims ? SIMS_STYLE : null);
            ph.distinctFit = base; ph.carriedFit = sp.fit;
          } catch (err) { ph.sims = was; t.checked = was; prog.textContent = couldnt("change the face", errWhy(err) || "Studio's tables didn't load"); }
          settings(); show();
        }
        if (t.id === "scPhAcc") { ph.accOn = t.checked; if (t.checked) sp.acc = accSeen(ph); else { delete sp.acc; delete sp.macc; if (sp.lens) ph.lensKept = sp.lens; delete sp.lens; } settings(); show(); }
        const lensed = lensChange(ph, t);   // (P8)
        if (lensed === "look") { const said = prog.textContent; t.disabled = true; waitText(prog, "Looking for the glasses in the photo…"); await lensLook(ph, sp); if (!box.isConnected) return; prog.textContent = said; }
        if (lensed) { if (lensed !== "sim") settings(); show(); }
        if (t.id.startsWith("scPhAcc-")) { const k = t.id.slice(8), m = {...(sp.acc || {})}, c = {...(sp.macc || {})}, [own, fam, look] = t.value.startsWith("c:") ? t.value.split(":") : []; delete c[k]; if (own) { m[k] = look; c[k] = fam; } else if (t.value) m[k] = t.value; else delete m[k]; sp.acc = m; if (Object.keys(c).length) sp.macc = c; else delete sp.macc; if (k === "glasses") { if (!m.glasses && sp.lens) { ph.lensKept = sp.lens; delete sp.lens; } settings(); } show(); }
        if (t.id.startsWith("scPhMk-")) { const k = t.id.slice(7), m = {...(sp.makeup || {})}; delete m[k]; if (t.value && !cid) m[k] = t.value; sp.makeup = m; setCmk(k, cid); show(); }
        if (t.id.startsWith("scPhMark-")) { const m = sp.marks?.[+t.id.slice(9)]; if (m) { if (t.checked) delete m.off; else m.off = true; show(); } }
        if (t.id === "scPhUeOn" || t.id === "scPhUeL") {   // (16 Dec 2026: the shadow under the eyes)
          const lv = t.id === "scPhUeL" ? t.value : t.checked ? set.querySelector("#scPhUeL")?.value || String(UE_LOOK[1][0]) : null;
          try { await setUnderEye(ph, lv); } catch (er) { toast(couldnt("change the shadow under the eyes", er), true); }
          show(); settings(); if (ph.hand) refreshHand();
          return;
        }
        if (t.id === "scPhHandKind") { ph.handKind = t.value; if (!ph.handColSet) ph.handSay = ""; return; }
        if (t.id === "scPhHandSize") { ph.handScale = t.value; return; }
        if (t.id === "scPhHandCol") { if (/^#[0-9a-f]{6}$/.test(t.value)) { ph.handCol = t.value; ph.handColSet = true; settings(); } return; }
        if (t.id === "scPhAgeOn") { if (t.checked) sp.agel = +(set.querySelector("#scPhAgeL")?.value || 1); else delete sp.agel; show(); settings(); }   // (Phase 4b, item 12)
        if (t.id === "scPhAgeL") { sp.agel = +t.value; show(); }
        if (t.id === "scPhByShape") { ph.byShape = t.checked; store.set("scPhByShape", ph.byShape); redoBox("scPhClothesBox"); if (ph.outfits) set.querySelector("#scPhOutfitFind:not(:disabled)")?.click(); }   // (P1; 2392: looked for again at once, as nothing said Look again was needed)
        if (t.id === "scPhBody") { if (t.value === "fit" || t.value === "fat") sp.body = t.value; else delete sp.body; setView("body"); show(); }   // (8.38: clothes and build are drawn at once, full length)
        if (t.id === "scPhOutfit") { const x = (ph.outfits || []).find(s => s[0] === t.value); const had = sp.bottom; wearFound(sp, t.value, t.value ? (x ? x[1] : sp.oname || "") : "", x?.[4], x?.[5]); if (sp.bottom && sp.bottom !== had) settings(); if (!sp.bottom) set.querySelector("#scPhWornWith")?.remove(); setView("body"); show(); }
        if (t.id === "scPhStyle") {
          const x = [...(ph.styles || [])].find(s => s[0] === t.value), at = x ? -1 : (ph.styles || []).findIndex(s => s[4]?.some(c => c[0] === t.value)), c = at >= 0 && ph.styles[at][4].find(q => q[0] === t.value);
          if (c) ph.styles[at] = [...c.slice(0, 3), ...ph.styles[at].slice(3)];   // (another colour of a style: it takes that style's place in the list)
          sp.style = t.value; sp.sname = t.value ? (x || c ? (x || c)[1].slice(0, 120) : sp.sname || "") : "";
          // (2253: their hair colour follows the one chosen, as it goes into the game in it: black in the picture was brown there. An elder's is grey)
          const of = !/^Elder/.test(ph.age || "") && (c || x?.[4]?.find(q => q[0] === t.value));
          if (of && of[5]) { sp.hairg = of[5]; sp.hair = customNow(sp.sex, ph.age || "Adult")?.hair?.find(q => q.id === of[5])?.hair || of[3] || sp.hair; }
          else if (of && HAIRS.some(h => h[0] === of[3])) { delete sp.hairg; sp.hair = of[3]; }
          const hc = set.querySelector("#scPhHair"), was = hc?.value;
          if (hc && of) { hc.value = sp.hairg ? "c:" + sp.hairg : sp.hair; if (hc.value !== was) (ph.chose ??= new Set()).add("hair"); }
          cantSay(); redoBox("scPhHairBox", true); show();
        }
        if (t.id === "scPhStrength") {   // (audit 20 Dec: not saved or moved while it fits, as a new photo isn't)
          ph.strength = +t.value / 100; const n = ++ph.run; ph.making = n; set.inert = true; waitText(prog, "Fitting the game's face sliders…");
          try { await fitNow(n); if (n !== ph.run) return; ph.making = 0; prog.textContent = "Done."; settings(); show(); }
          catch (er) { if (n === ph.run) prog.textContent = couldnt("fit the face", er); }
          finally { if (ph.making === n) { ph.making = 0; set.inert = false; } }
        }
      });
      // (16 Dec 2026) marks placed by hand: their face drawn again after each change, a mark where they click (or
      // where the arrow keys aim, with Enter)
      const refreshHand = async () => {
        const n = ph.handN = (ph.handN || 0) + 1, sp = ph.spec;
        try {
          const v = await handView(ph);
          if (n !== ph.handN || !ph.hand || ph.spec !== sp || !box.isConnected) return;
          ph.handView = v;
          if (ph.handSay === "Drawing their face…") ph.handSay = "";
          const kb = document.activeElement?.id === "scPhHandCv";
          if (kb) paintHand(set, ph); else settings();
        } catch (er) { if (n === ph.handN && box.isConnected) { ph.handSay = couldnt("draw their face", er); settings(); } }
      };
      const placeHand = (x, y) => {
        const v = ph.handView, sp = ph.spec;
        if (!v || !sp || !(x >= 0 && y >= 0 && x <= 1 && y <= 1)) return;
        const kb = document.activeElement?.id === "scPhHandCv";
        if ((sp.marks || []).length >= 40) { ph.handSay = "That's the most marks a Sim can have."; ph.handFocus = kb; return settings(); }
        const kind = MARK_ADD[ph.handKind] ? ph.handKind : "mole", scale = HAND_SCALE.find(s => s[0] === ph.handScale)?.[2] || 1;
        const face = v.L ? Math.hypot((v.L[10].x - v.L[152].x) * HAND_SIZE, (v.L[10].y - v.L[152].y) * HAND_SIZE) : 0;
        const where = v.L ? markPlace(v.L.map(q => [q.x * HAND_SIZE, q.y * HAND_SIZE]), x * HAND_SIZE, y * HAND_SIZE) : "";
        const skin = pictureSkin(v.cv, x, y), hex = ph.handColSet && /^#[0-9a-f]{6}$/.test(ph.handCol || "") ? ph.handCol : hexOf(skin.map((c, i) => c * HAND_TINT[kind][i]));
        const m = handMarkAt(v, kind, x, y, {face, scale, hex, where});
        if (!m) { ph.handSay = "That's not on their face. Click on their skin."; ph.handFocus = kb; return settings(); }
        sp.marks = [...(sp.marks || []), m].slice(0, 40); chosen("marks");
        if (!ph.handColSet) ph.handCol = hex;
        ph.handSay = `Added: ${markName(m).toLowerCase()}.`; ph.handFocus = kb;
        show(); settings(); refreshHand();
      };
      set.addEventListener("keydown", e => {
        if (e.target.id !== "scPhHandCv" || !ph.handView) return;
        const d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key];
        if (d) { e.preventDefault(); const at = ph.handAim ||= [0.5, 0.45]; at[0] = Math.max(0, Math.min(1, at[0] + d[0] / 64)); at[1] = Math.max(0, Math.min(1, at[1] + d[1] / 64)); paintHand(set, ph); }
        else if ((e.key === "Enter" || e.key === " ") && ph.handAim) { e.preventDefault(); placeHand(...ph.handAim); }
      });
      set.addEventListener("click", async e => {
        const g = e.target.closest("[data-ph-grp]");
        if (g) { store.set("scPhGroup", g.dataset.phGrp); settings(); return; }
        if (e.target.closest("#scPhMarkAdd")) { ph.markKind = set.querySelector("#scPhMarkKind")?.value || "mole"; ph.markPick = ph.markKind; ph.refPick = false; settings(); return; }   // (Phase 4b, item 11)
        if (e.target.closest("#scPhMarkNo")) { ph.markPick = null; settings(); return; }
        if (e.target.closest("#scPhHand")) { ph.hand = true; ph.handSay = "Drawing their face…"; ph.handAim = null; settings(); refreshHand(); return; }   // (16 Dec 2026)
        if (e.target.closest("#scPhSolidAgain")) { ph.solidOf = null; const sp = ph.spec; solidOf(ph).then(() => { if (ph.spec === sp && sp.solid) { wearSolid(ph, sp); settings(); show(); } }); return; }   // (P9)
        if (e.target.closest("#scPhSolidWear")) { takeSolid(ph, ph.spec); chosen("beard"); settings(); show(); return; }   // (2344)
        if (e.target.closest("#scPhLensAgain")) { ph.spec.lens = lensFind(ph, true); settings(); show(); return; }   // (P8)
        if (e.target.closest("#scPhHandDone")) { ph.hand = false; ph.handView = null; ph.handSay = ""; settings(); return; }
        if (e.target.closest("#scPhHandAuto")) { ph.handColSet = false; settings(); return; }
        if (e.target.id === "scPhHandCv") { const r = e.target.getBoundingClientRect(); ph.handAim = null; placeHand((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height); return; }
        { const del = e.target.closest("[data-ph-mark-del]");
          if (del) { const i = +del.dataset.phMarkDel, sp = ph.spec, m = sp.marks?.[i];
            if (m) { chosen("marks"); sp.marks = sp.marks.filter((_, j) => j !== i); if (!sp.marks.length) delete sp.marks; ph.handSay = `Removed: ${markName(m).toLowerCase()}.`; show(); settings(); if (ph.hand) refreshHand(); }
            return; } }
        if (e.target.closest("#scPhMarksFind") && ph.L && !ph.finding) {   // (Phase 2, 2.5)
          ph.finding = true; settings();
          const src = ph.src, still = () => ph.src === src && box.isConnected;
          try {
            waitText(prog, "Looking for skin marks in the photo…");
            const mk = await photoMarks(ph);
            if (!still()) return;
            ph.marksLooked = true;
            if (mk.length) ph.spec.marks = mk; else delete ph.spec.marks;
            prog.textContent = mk.length ? `Found ${mk.length === 1 ? "one skin mark" : mk.length + " skin marks"}; untick any to leave it off.` : "No skin marks found in the photo.";
            show();
          } catch (er) { if (still()) prog.textContent = couldnt("look for skin marks", errWhy(er) || "the photo model didn't start"); console.warn("skin marks:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhCheck") && !ph.finding) {   // (Phase 2, 2.3)
          stopLooking(); ph.finding = true; ph.check = null; settings();
          const src = ph.src, still = () => ph.src === src && box.isConnected;
          try {
            ph.check = await closerMatches(ph, txt => { if (still()) waitText(prog, txt); });
            if (!still()) return;
            prog.textContent = ph.check.length ? "Closer matches found: tick the ones to use. Nothing changes until you press Use the ticked ones."
              : ph.L ? "Nothing closer: what they have is still the nearest of everything there is now."
              : ph.spec.codes ? "Nothing closer for their colours. Their photo wasn't kept, so the hairstyle and clothes can't be checked."
              : "Their photo wasn't kept and no colours from it were stored, so there's nothing to compare.";
          } catch (er) { if (still()) prog.textContent = couldnt("check for closer matches", errWhy(er) || "the photo model didn't start"); console.warn("closer matches:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhCheckUse") && ph.check?.length) {
          const before = JSON.parse(JSON.stringify(ph.spec)), sp = ph.spec;
          let n = 0;
          ph.check.forEach((c, i) => { if (box.querySelector(`#scPhCheck-${i}`)?.checked) { c.apply(sp); n++; } });
          if (!n) { prog.textContent = "Nothing was ticked, so nothing changed."; return; }
          ph.checkUndo = before; ph.check = null;
          prog.textContent = "Changed here. Press Save to keep them, or Put back to undo.";
          settings(); show();
          return;
        }
        if (e.target.closest("#scPhCheckBack") && ph.checkUndo) {
          ph.spec = ph.checkUndo; ph.checkUndo = null; ph.check = null;
          prog.textContent = "Put back as they were.";
          settings(); show();
          return;
        }
        if (e.target.closest("#scPhCheckNo")) { ph.check = null; prog.textContent = "Kept as they are."; settings(); return; }
        const onl = e.target.closest("[data-ph-online]");
        if (onl && ph.L && PHOTO_ONLINE) closeWard();
        if (onl && ph.L && PHOTO_ONLINE) return onlinePanel(box.querySelector("#scPhOnline"), ph, onl.dataset.phOnline, {redraw: () => { if (box.isConnected) { settings(); show(); } }, hairPh});   // (Phase 4b, 2c)
        if (e.target.closest("#scPhWardOpen") && ph.spec) return chooseClothes();
        if (e.target.closest("#scPhOutfitFind") && ph.L && !ph.finding) {   // (0.50)
          stopLooking(); ph.finding = true; settings();
          const src = ph.src, L = ph.L, still = () => ph.src === src && ph.L === L && box.isConnected;
          try {
            waitText(prog, "Finding their clothes in the photo…");
            const seen = hairPh(), got = await closestOutfits(seen, pct => { if (still()) waitText(prog, `Comparing the outfits${ph.outfits ? "" : " (slower the first time)"}: ${pct}%`); }, "", false, !!ph.byShape);
            if (!still()) return;
            const instead = ph.byShape && seen.shapeSaid || "";
            ph.outfits = got.slice(0, 5);
            if (ph.outfits.length) { const [k, nm, , , part, low] = ph.outfits[0]; wearFound(ph.spec, k, nm, part, low); setView("body"); show(); }
            prog.textContent = ph.outfits.length ? instead + `The closest is on them${ph.spec.bottom ? LOW_FOUND.get(ph.spec) === ph.spec.bottom ? ", top and bottom" : ", with the bottom you chose" : ""}; the others are listed under it.` : "Couldn't find an outfit to compare: none of them could be read.";
          } catch (er) { if (still()) prog.textContent = couldnt("find the closest outfits", errWhy(er) || "the photo model didn't start", "Close this window and open it again."); console.warn("outfits:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhCloser") && ph.L && !ph.finding) {   // (0.62)
          ph.finding = true; settings();
          const n = ph.run, src = ph.src, still = () => n === ph.run && ph.src === src && box.isConnected;
          try {
            waitText(prog, "Starting the face recogniser…");
            const was = ph.spec.fit;
            const fit = await closer(n, LIKENESS_TRIES, {...was}, (k, all) => { if (still()) waitText(prog, `Trying slider changes: ${Math.round(100 * k / all)}%`); });
            if (!still()) return;
            if (!ph.likeness) prog.textContent = "Couldn't look for a closer likeness: the Sim's drawing couldn't be compared with the photo. Try again.";
            else if (ph.spec.fit !== was) prog.textContent = "Stopped: a slider was moved meanwhile, so that change is kept. Try again to look further.";
            else if (ph.likeness[1] > ph.likeness[0]) { ph.spec.fit = fit; show(); prog.textContent = "Found a closer likeness. Undo it by moving How closely to follow the photo."; }
            else prog.textContent = "Couldn't find a closer likeness: none of the changes looked more like the photo.";
          } catch (er) { if (still()) prog.textContent = couldnt("look for a closer likeness", errWhy(er) || "the face recogniser didn't start"); console.warn("likeness:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (e.target.closest("#scPhShapeModel")) return shapeModelGet(() => box.isConnected, () => redoBox("scPhClothesBox"));
        if (e.target.closest("#scPhHairModel")) return hairModelGet(() => box.isConnected, () => redoBox("scPhHairBox"));
        const drop = e.target.closest("#scPhEarDrop");   // (P5: the hanging earrings offered)
        if (drop) { ph.spec.acc = {...(ph.spec.acc || {}), earrings: drop.dataset.look}; chosen("acc"); settings(); show(); return; }
        if (e.target.closest("#scPhStyleFind") && ph.L && !ph.finding) {   // (0.48)
          stopLooking(); ph.finding = true; settings();
          const src = ph.src, L = ph.L, still = () => ph.src === src && ph.L === L && box.isConnected;   // (the photo and face as they were: a slider moved meanwhile doesn't matter)
          try {
            ph.hairAge = ph.age || "Adult";
            const map = await headMap(ph.spec.sex, ph.hairAge);
            waitText(prog, "Finding the hair in the photo…");
            const got = await closestHair(hairPh(), map, pct => { if (still()) waitText(prog, `Comparing the hairstyles: ${pct}%`); });
            if (!still()) return;
            ph.styles = ordinaryFirst(got.slice(0, 5));
            if (ph.styles.length) {
              ph.spec.style = ph.styles[0][0]; ph.spec.sname = ph.styles[0][1].slice(0, 120);
              if (!still()) return;
              show();
            }
            prog.textContent = ph.styles.length ? "The closest is on them; the others are under Hairstyle." : "Couldn't find a hairstyle to compare: none of them could be read.";
          } catch (er) { if (still()) prog.textContent = couldnt("find the closest hairstyles", errWhy(er) || "the photo model didn't start"); console.warn("hairstyles:", er); }
          finally { ph.finding = false; if (box.isConnected) settings(); }
          return;
        }
        if (ph.game && await photoGameClick(ph, e, drawn => { if (!box.isConnected) return; settings(); if (drawn) show(); })) return;
        if (e.target.closest("#scPhShare")) return window.Studio?.share("photo", [ph.id]);   // (phase 4.3)
        if (e.target.closest("#scPhDel")) {
          let got;
          try { got = await api("/api/studio/photosim/delete", {id: ph.id}); } catch (er) { return toast(couldnt("remove them", er), true); }
          PH.sims = null; window.Studio?.photosChanged?.(); closeDialog();
          toast("Removed from the Sims you've made", false, 8000, {action: {label: "Undo", run: async () => {
            try { await api("/api/studio/photosim", {sim: got.was, id: got.was.id}); PH.sims = null; window.Studio?.photosChanged?.(); S.actors.forEach(a => { if (a.rec.photo === got.was.id) { a.loaded = ""; a.err = ""; } }); kidsOfPhoto(got.was.id); await refresh(); render(); sideAndTop(); }
            catch (er) { toast(couldnt("put them back", er), true); }
          }}});
          for (const k of [...stageCache.keys()]) if (k.startsWith("photo|")) stageCache.delete(k);
          S.actors.forEach(a => { if (a.rec.photo === ph.id) { a.loaded = ""; a.stage = null; a.sk = null; } });
          kidsOfPhoto(ph.id);
          await refresh(); render(); return sideAndTop();
        }
        if (e.target.closest("#scPhSave")) {
          if (ph.saving) return;
          if (set.inert) { if (ph.thenShut) toast("Their face is still being worked out. Save once it's done, or press Close.", true, 0, {noDetails: true}); ph.thenShut = false; return; }   // (audit 20 Dec: a second click made a second photo Sim; none while a fit is made)
          ph.saving = true;
          try {
          if (PH.onlineUnkept?.()) { prog.textContent = "They're trying on something not installed. Keep it, or choose another, before saving."; return; }   // (Phase 4b, 2c)
          const sp = ph.spec;
          sp.name = (box.querySelector("#scPhName")?.value || sp.name).trim().slice(0, 60) || blankName(ph);
          const keep = !!box.querySelector("#scPhKeep")?.checked;
          // (1693: unticked before the other photos were back in the window, their files went, and ticking it again couldn't bring
          // them back: held here first, and sent again then)
          // (1701: only where they're let go of below; where they stay with the Sim, each Save sent them all again, twice as many each time)
          if (keep) await photosAgain(ph);
          const letAll = !keep && !(ph.unread.length && box.querySelector("#scPhKeepRow")?.hidden);
          if (letAll && ph.unread.length) { ph.let = [...(ph.let || []), ...ph.unread]; await Promise.all(ph.let.map(async k => { try { const r = k.held ? null : await fetch(`/api/studio/picture?id=${k.photo}`); if (r?.ok) k.held = await r.blob(); } catch {} })); }
          if (!keep) { sp.photo = ""; ph.kept = null; ph.keptId = ""; for (const m of ph.more || []) m.pic = ""; }   // (1580: the tracker lets go of the picture files too, so ticking it again sends them afresh)
          else if (ph.src && !(ph.kept && ph.kept === ph.src)) {   // (0.49: a photo not sent yet)
            try {
              const blob = await new Promise(ok => ph.src.toBlob(ok, "image/jpeg", 0.9));
              if (!blob) throw new Error("this window couldn't make the picture");
              const data = await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the photo couldn't be read")); rd.readAsDataURL(blob); });
              sp.photo = (await api("/api/studio/picture", {data})).id || "";
              ph.kept = ph.src; ph.keptId = sp.photo;
            } catch (er) { return toast(`Couldn't keep the photo: ${stopped(why(er))} Try again, or untick Keep the photos.`, true); }
          }
          else if (ph.keptId) sp.photo = ph.keptId;   // (1491: the face made again starts a new spec, with no photo in it, and the kept one was let go of)
          // (ph.unread: kept photos not back in the window, as the first one's missing or they're still loading: they stay with the Sim)
          if (letAll) { delete sp.photos; ph.unread = []; }
          else {   // (13 Dec 2026) the other photos too, each sent once
            try {
              for (const k of (ph.let || []).slice()) {
                if (k.held) k.photo = (await api("/api/studio/picture", {data: await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the photo couldn't be read")); rd.readAsDataURL(k.held); })})).id || k.photo;
                ph.let = ph.let.filter(x => x !== k); if (k.held) ph.unread.push(k);
              }
              const out = ph.unread.map(k => ({photo: k.photo, kind: k.kind, ...(k.yaw === undefined ? {} : {yaw: k.yaw})}));
              for (const m of ph.more || []) {
                if (!m.pic) {
                  const blob = await new Promise(ok => m.src.toBlob(ok, "image/jpeg", 0.9));
                  if (!blob) throw new Error("this window couldn't make the picture");
                  const data = await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the photo couldn't be read")); rd.readAsDataURL(blob); });
                  m.pic = (await api("/api/studio/picture", {data})).id || "";
                }
                if (m.pic) out.push({photo: m.pic, kind: m.kind, yaw: +m.yaw.toFixed(3)});
              }
              // (1514: one that came back into the window while another was being sent was in both lists)
              const once = out.filter((x, n) => out.findIndex(y => y.photo === x.photo) === n);
              if (once.length > 5) toast(`Only five other photos can be kept with them, so ${once.length === 6 ? "the last one isn't" : `the last ${once.length - 5} aren't`}.`, false, 8000, {one: "photos"});
              if (once.length) sp.photos = once.slice(0, 5); else delete sp.photos;
            } catch (er) { return toast(`Couldn't keep the other photos: ${stopped(why(er))} Try again, or untick Keep the photos.`, true); }
          }
          let got;
          const sent = photoKey(ph), pick = ph.pick || 0;   // (8.38: what's being saved; anything changed while it's on its way is still unsaved)
          try { got = await api("/api/studio/photosim", {sim: photoSent(ph), id: ph.id}); }   // (Phase 2: custom skin, colours and make-up; the photo's colours)   // (0.70c: glasses and jewellery, when ticked; 0.72: the body shape)
          catch (er) { return toast(couldnt("save them", er), true); }
          window.Studio?.photosChanged?.();
          ph.saved = sent; ph.savedPick = pick; ph.savedKeep = keep; lowKeep(got.id || ph.id, ph.spec);
          box.querySelector("#scPhLeave")?.remove();   // (Close without saving? is answered)
          const mates = S.actors.map(a => [a, mateOf(a.rec)]).filter(([, m]) => ph.id && m?.photo === ph.id).map(([a, m]) => [a, m, ageOf(m)]);
          await photoSims(true);
          if (ph.id) {   // (changed: everyone in the scene who is them drawn again; the box stays, for In the game)
            S.actors.forEach(a => { if (a.rec.photo === ph.id) { a.loaded = ""; a.stage = null; } });
            mates.forEach(([a, m, age]) => { if (ageOf(m) !== age) { a.handed = handTurns(a); a.loaded = ""; a.stage = null; } });   // (1765: the other half of a couple pose fits their age)
            for (const kept of [stageCache, useCache]) for (const k of [...kept.keys()]) if (k.startsWith("photo|")) kept.delete(k);
            kidsOfPhoto(ph.id);
            toast("Saved");
            { const h = box.querySelector("#scDlgT"); if (h && box.isConnected) h.textContent = `Change ${ph.spec.name}`; }   // (1919)
            if (box.isConnected) settings();
            return refresh().then(() => { render(); sideAndTop(); });
          }
          // (Part 7) saved and added: the box stays open on its next step, Put in the game
          ph.id = got.id; ph.game = null;   // (8.38: saved from here on, so × closes without asking)
          { const h = box.querySelector("#scDlgT") || document.getElementById("scDlgT"); if (h) h.textContent = `Change ${ph.spec.name}`; }
          if (S.onlyMaker && !S.scene.sims.length && !S.scene.items.length) {   // (plan 302) this window was opened alone: no scene is started behind it
            if (!box.isConnected) return;
            prog.textContent = "Saved; Put in the game is below.";
            settings();
            toast("Saved", false, 10000, {action: {label: "Add to a new scene", run: () => addPhoto(got.id)}});
            return requestAnimationFrame(() => box.querySelector(".sc-phgame")?.scrollIntoView({block: "nearest", behavior: smooth()}));
          }
          const added = await addPhoto(got.id);
          if (!box.isConnected) return;
          prog.textContent = added ? "Saved and added to the scene; Put in the game is below." : "Saved, but not added to the scene; Put in the game is below.";
          settings();
          requestAnimationFrame(() => box.querySelector(".sc-phgame")?.scrollIntoView({block: "nearest", behavior: smooth()}));
          } finally {
            ph.saving = false;
            if (ph.thenShut) { ph.thenShut = false; if (box.isConnected && PH.open === ph && !photoLeft()) shut(); else leftSaid(false); }   // (plan 264: Save and close; not saved, the window stays)
          }
        }
      });
      // a changed Sim's photo, on show again: its face found, and their other photos (0.49; its own function from 8.41)
      const readKept = async src => {
        try {
          waitText(prog, "Finding the face in the photo…");
          const faces = await findFaces(src);
          if (!box.isConnected || ph.src !== src) return;
          ph.faces = faces; ph.pick = Math.min(edit.pick || 0, Math.max(0, faces.length - 1));
          ph.L = faces[ph.pick]?.L || null;
          if (ph.L) { try { const c = await photoColours(src, ph.L, null, {look: false}); ph.codes = c.codes; ph.look = {...c.look, ...(edit.look?.hair ? {hair: edit.look.hair} : {})}; } catch {} }   // (0.77: the photo's colours, for a recolour in them)
          if (ph.L && ph.spec?.sex) ph.browRead = await photoBrow(ph).catch(er => { console.warn("brows:", er); return null; });   // (2356: Brows in the photo's colour, for a Sim opened again too)
          if (!box.isConnected || ph.src !== src) return;
          for (const k of [...(ph.let || []), ...ph.unread]) {   // (13 Dec 2026: their other kept photos)
            try {
              const r2 = k.held ? null : await fetch(`/api/studio/picture?id=${k.photo}`);
              if (r2 && !r2.ok) { if (r2.status === 404) ph.unread = ph.unread.filter(x => x !== k); continue; }
              const bm = await createImageBitmap(k.held || await r2.blob()), c2 = document.createElement("canvas");
              c2.width = bm.width; c2.height = bm.height; c2.getContext("2d").drawImage(bm, 0, 0); bm.close?.();
              const L2 = k.kind === "back" ? null : (await findFaces(c2))[0]?.L || null;
              const read2 = L2 ? faceYaw(L2) : 0, m2 = {key: `m${++ph.moreN}`, src: c2, name: `${ANGLE_KINDS.find(a => a[0] === k.kind)?.[1] || "Other"} photo`, L: L2, yaw: yawAs(k.kind, read2), read: read2, kind: L2 || k.kind === "back" ? k.kind : "back", pic: k.photo};
              m2.q = await photoQuality(m2).catch(() => null);
              if (!ph.unread.includes(k)) m2.pic = "";   // (saved without its photos meanwhile)
              if (!box.isConnected || ph.src !== src) return;
              ph.more.push(m2); ph.unread = ph.unread.filter(x => x !== k); if (ph.let) ph.let = ph.let.filter(x => x !== k);
            } catch {}
            if (!box.isConnected || ph.src !== src) return;
          }
          drawFaces(); photosHtml(); settings();
          prog.textContent = ph.L ? "Their photos, as kept. Change anything in the settings." : "Their photo, as kept; the face model couldn't find the face in it again.";
        } catch (er) { if (box.isConnected && ph.src === src) { drawFaces(); prog.textContent = `Their photo, as kept. Couldn't find the face in it: ${stopped(why(er, "the face model didn't start"))} Try again later.`; } }
      };
      // (8.41) a Sim made before photos were kept: their photo given back, with the face left as it was saved
      box.querySelector("#scPhAgainGo")?.addEventListener("click", () => box.querySelector("#scPhAgainIn").click());
      box.querySelector("#scPhAgainIn")?.addEventListener("change", async e => {
        const f = e.target.files[0]; e.target.value = "";
        if (!f) return;
        if (f.size > 25e6) return photoWrong("it's bigger than 25 MB. Try a smaller one.");
        let bmp;
        try { bmp = await createImageBitmap(f, {imageOrientation: "from-image"}); } catch { return photoWrong(Studio.badPicture(f)); }
        photoRight();
        if (!box.isConnected) return bmp.close?.();
        const k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), cv = box.querySelector("#scPhPhoto"), src = document.createElement("canvas");
        src.width = cv.width = Math.round(bmp.width * k); src.height = cv.height = Math.round(bmp.height * k);
        src.getContext("2d").drawImage(bmp, 0, 0, src.width, src.height); bmp.close?.();
        cv.getContext("2d").drawImage(src, 0, 0);
        ph.src = src; ph.cv = cv; cv.hidden = false; cv.parentElement.hidden = false;
        box.querySelector("#scPhKeepRow").hidden = false; box.querySelector("#scPhKeep").checked = ph.keep = true;
        box.querySelector("#scPhAgain").hidden = true;
        if (bare) box.querySelector("#scNwBox").hidden = true;
        mainBtn(); steps();
        await readKept(src);
        if (box.isConnected && ph.src === src && ph.L) prog.textContent = "Their photo is back. Save to keep it with them.";
      });
      (async () => {   // (the sliders' names, from the game's own face basis, once)
        const ready = (async () => {
          if (!S.photoSliders) { const got = await api(`/api/studio/photo/sliders.json`).catch(() => null); if (Object.keys(got?.sliders || {}).length) { S.photoSliders = got.sliders; S.photoReach = got.reach; S.photoSpread = got.spread; } }
          if (edit && !made) try { await headMap(edit.sex, ph.age); } catch {}
        })();
        if (edit) {   // (2348: a saved Sim's settings wait for the game's files, over a minute on a busy PC, and nothing said so)
          let bar = false;
          await whileDrawing(ready, (pct, text) => { if (box.isConnected && !ph.src) { bar = true; waitText(prog, (text || "Reading the game's 3D files") + (pct == null ? "…" : `: ${pct}%`)); } });
          if (!box.isConnected) return;
          if (bar && !ph.src) prog.textContent = "";
          settings(); show();
          if (bare) newSimWire(ph, box, {settings, show, mainBtn});   // (N1)
        } else await ready;
        if (edit?.photo) {   // (0.49)
          let src = null, gone = false;
          ph.keptId = edit.photo;   // (1651: theirs from the start, so a save before it's shown, or when it can't be, leaves it with them)
          try {
            const r = await fetch(`/api/studio/picture?id=${edit.photo}`);
            gone = r.status === 404;
            if (!r.ok) throw new Error("not read");
            const bmp = await createImageBitmap(await r.blob()), cv = box.querySelector("#scPhPhoto");
            src = document.createElement("canvas");
            src.width = cv.width = bmp.width; src.height = cv.height = bmp.height;
            src.getContext("2d").drawImage(bmp, 0, 0); bmp.close?.();
            if (!box.isConnected) return;
            ph.src = src; ph.cv = cv; ph.kept = ph.keptId ? src : null; cv.hidden = false; cv.parentElement.hidden = false;
          } catch {   // (it's gone: not kept again unless another photo is chosen; 1651: only when it really is, as Save lets go of the file)
            if (box.isConnected && !gone) { box.querySelector("#scPhAgain").hidden = false; box.querySelector("#scPhAgain .hint").textContent = "Their photo couldn't be opened just now, but it's still kept with them. Close this and open it again to see it. A photo added now takes its place when you save."; }
            else if (box.isConnected) { ph.keptId = ""; prog.textContent = "Their kept photo isn't there any more."; ph.spec.photo = ""; ph.keep = ph.savedKeep = false; box.querySelector("#scPhKeep").checked = false; box.querySelector("#scPhKeepRow").hidden = true; box.querySelector("#scPhAgain").hidden = false; }
            return;
          }
          await readKept(src);
        }
      })();
    });
  }

