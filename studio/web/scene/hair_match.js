  // ---- (637's other half, 28 Dec 2026) The closest hairstyle by its look, not only its outline: the hair in the photo and
  // a drawing of each hairstyle on the plain head, compared by SigLIP 2's picture half (Find online's model, only when it's
  // already on this PC; without it closestHair's outline decides, as before). Each hairstyle is drawn once in brown, face
  // on and part turned (from the side too found no more of 78 photos' styles, 31 first with it and 32 without). The game's own come worked out (hair_looks.json, tools/hair_looks.py); a Downloads
  // one's numbers are worked out here the first time, the likeliest by outline first, and kept (server_parts/hair_looks.py).
  const HAIR_BY_LOOK = true;   // (false: the outline alone, as up to 8.97)
  const HAIR_LOOK_TURNS = [0, 0.6], HAIR_LOOK_SIZE = 256, HAIR_LOOK_FRAME = 0.58, HAIR_LOOK_LEAST = 12, HAIR_LOOK_NEW = 12;
  const hairLooks = new Map();   // (an ID, hairLookId: its drawings' numbers, or null where it couldn't be drawn)
  let hairShipP = null;
  const unit = v => { let n = 0; for (const x of v) n += x * x; n = Math.sqrt(n) || 1; return Array.from(v, x => x / n); };
  // a hairstyle's numbers as they're kept: each view's 768 as signed bytes, the largest 127
  function hairPack(views) {
    const b = new Uint8Array(768 * views.length);
    views.forEach((v, k) => { const m = Math.max(...v.map(Math.abs)) || 1; v.forEach((x, i) => { b[768 * k + i] = Math.round(x / m * 127) & 255; }); });
    let s = "";
    for (const x of b) s += String.fromCharCode(x);
    return btoa(s);
  }
  function hairUnpack(text) {
    const b = Int8Array.from(atob(text), c => c.charCodeAt(0)), out = [];
    for (let k = 0; k + 768 <= b.length; k += 768) out.push(unit(b.subarray(k, k + 768)));
    return out;
  }
  // which of a style's colours is drawn, and what it's kept under: a Downloads one's file, size and time too
  const hairLookId = (x, age, sex) => { const [, name, file, , stamp] = hairIn(x[4], "brown"); return `${age}|${sex}|${name}` + (file ? `|${file}|${stamp || ""}` : ""); };
  async function hairDrawings(key, sex, age, map) {
    const spec = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", style: key};
    const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(age)}&spec=${encodeURIComponent(JSON.stringify(spec))}`);
    if (got?.error || !got?.face?.hair) return null;
    const out = [];
    for (const t of HAIR_LOOK_TURNS) out.push((await drawHead(got.face, HAIR_LOOK_SIZE, {...map.opts, hair: true, asSeen: true, bg: [235, 235, 235], frame: HAIR_LOOK_FRAME, ...(t ? {turn: [t, 0]} : {})})).cv);
    return out;
  }
  async function hairLookOf(x, age, sex, map) {
    try {
      const cvs = await hairDrawings(hairIn(x[4], "brown")[0], sex, age, map), v = [];
      for (const cv of cvs || []) v.push(await sigEmbed(cv, null, null));
      return v.length ? v : null;
    } catch (e) { console.warn("a hairstyle couldn't be drawn:", x[1], e); return null; }
  }
  // is the model here, with what's kept read in; {model, model_job, model_mb}
  async function hairLooksReady() {
    const got = await api("/api/studio/photo/hairlooks.json");
    if (!got?.model) return got || {};
    hairShipP ||= fetch("/studio/hair_looks.json").then(r => { if (!r.ok) throw new Error("the hairstyles' numbers aren't here"); return r.json(); }).then(d => { if (d.model !== got.of) throw new Error("the hairstyles' numbers are another model's"); return d.looks; });
    const ship = await hairShipP.catch(e => { hairShipP = null; throw e; });
    for (const all of [ship, got.looks || {}]) for (const [k, v] of Object.entries(all)) if (!hairLooks.has(k)) hairLooks.set(k, hairUnpack(v));
    return got;
  }
  // list: closestHair's own, [[key, name, file, outline score, colours], ...]. Gives each one's likeness in its place (-1 for
  // one not worked out yet, or that couldn't be drawn), or null where the outline has to do
  async function hairByLook(ph, map, list, say) {
    PH.hairNeeds = null;
    const got = await hairLooksReady();
    if (!got.model) { PH.hairNeeds = got; return null; }
    const age = ph.hairAge || "Adult", sex = ph.spec.sex, {means} = await sigModel();
    const ids = list.map(x => hairLookId(x, age, sex)), todo = list.map((x, i) => i).filter(i => !hairLooks.has(ids[i])).sort((a, b) => list[b][3] - list[a][3]).slice(0, PH.hairNew ?? HAIR_LOOK_NEW);
    if (todo.length) {
      const face = map.turn ? await headMap(sex, age) : map, keep = {};
      for (const [n, i] of todo.entries()) {
        const v = await hairLookOf(list[i], age, sex, face);
        hairLooks.set(ids[i], v);
        if (v && ids[i].split("|").length === 5 && !ids[i].endsWith("|")) keep[ids[i]] = hairPack(v);
        say?.(Math.round(100 * (n + 1) / todo.length));
      }
      if (Object.keys(keep).length) api("/api/studio/photo/hairlooks", {looks: keep}).catch(e => console.warn("the hairstyles' numbers weren't kept:", e));
    }
    const own = ids.map(id => hairLooks.get(id) || null), all = own.filter(Boolean).flat();
    if (all.length < HAIR_LOOK_LEAST * HAIR_LOOK_TURNS.length) return null;   // (too few to know what's usual: one being tried on)
    const mean = all[0].map((_, k) => all.reduce((t, v) => t + v[k], 0) / all.length), off = v => unit(v.map((x, k) => x - mean[k]));   // (what every drawing shares taken off)
    const box = onlineBox({cv: ph.src, L: ph.L}, "hair"), W = ph.src.width, usual = means.photo;
    const mine = [await sigEmbed(ph.src, box, usual), await sigEmbed(asSeen(ph.src), [W - box[2], box[1], W - box[0], box[3]], usual)];
    const dot = (a, b) => { let t = 0; for (let k = 0; k < a.length; k++) t += a[k] * b[k]; return t; };
    return own.map(vs => vs ? Math.max(...vs.map(off).flatMap(v => mine.map(m => dot(v, m)))) : -1);
  }
  // under Hairstyle, once a search has had to go by the outline alone: the model Find online uses, for closer ones
  function hairModelHtml() {
    const n = PH.hairNeeds;
    if (!n || n.model || !n.on) return "";
    const run = n.model_job?.state === "running";
    return `<p class="hint">Closer hairstyles need a picture-matching model on this PC (${n.model_mb || 107} MB, downloaded once from the tracker's GitHub page).</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scPhHairModel"${run ? " disabled" : ""}>Get the model</button></div>`
      + (run ? progOfHtml(n.model_job.progress, "Downloading the picture-matching model", true) : "")
      + (n.model_job?.state === "error" ? `<p class="hint sc-err" role="alert">${esc(n.model_job.error)}</p>` : "");
  }
  // its button: fetched in the background, said as it goes; draw: the Hairstyle box again
  async function hairModelGet(here, draw) {
    try {
      const got = await api("/api/studio/online/model/get", {});
      if (got.error) return toast(got.error, true);
      await hairModelWatch(here, draw);
    } catch (e) { toast(couldnt("get the model", e), true); }
  }
  // the bar kept going, in whichever photo's window is open while it's fetched (2215: another one's stood still at what it was)
  let watching = null;
  async function hairModelWatch(here, draw) {
    if (watching?.()) return;
    watching = here;
    try {
      while (here()) {
        PH.hairNeeds = await api("/api/studio/photo/hairlooks.json"); draw();
        if (PH.hairNeeds.model) return toast("The model is here. Press Look again under Hairstyle; the first look takes about half a minute.");
        if (PH.hairNeeds.model_job?.state !== "running") return;
        await new Promise(r => setTimeout(r, 1500));
      }
    } catch (e) { toast(couldnt("get the model", e), true); }
    finally { if (watching === here) watching = null; }
  }
