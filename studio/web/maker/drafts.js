  // ---------------------------------------------------------------- (8.37, item 26) drafts
  // A part of maker.js.
  // What's being made is kept as it's made (<data>/studio/drafts, studio_server.MakerDrafts), so closing the window,
  // All kinds or the tracker loses nothing: Carry on, on the start screen, opens it again. A draft never goes into the
  // game itself (Put in the game makes it again from the game's files).
  const DRAFTABLE = new Set(["pets", "hair", "clothes", "furniture", "makeup", "eyes", "accessories", "skins", "walls", "hairstyles"]);
  // (8.44) tables and decor: their form, what's marked on the photo, and the photo
  const FORMS = {tables: () => M.tb, decor: () => M.dc};
  const FORM_KEYS = {tables: ["kind", "width", "depth", "top", "leg", "base", "price", "top_finish", "frame_finish", "desc", "legs", "bedding"],
                     decor: ["way", "height", "turn", "detail", "smooth", "price", "desc", "outline", "closed"]};
  const form = () => { const F = FORMS[M.kind]?.(); return F?.info ? F : null; };
  const draftable = () => DRAFTABLE.has(M.kind) && !!(M.item && M.plan) || !!form();
  const formState = F => Object.fromEntries(FORM_KEYS[M.kind].map(k => [k, F[k]]));
  const formSig = F => JSON.stringify([F.name, formState(F), F.photo?.full && (F.photo.no ||= ++photoNo), F.photo?.marks, F.photo?.boxes, F.photo?.known]);
  let photoNo = 0;
  function formOut(pictures) {
    const F = form(), P = F.photo;
    return {kind: M.kind, only: "", item: {key: M.kind === "tables" ? F.kind : "decor"}, name: F.name.slice(0, 200), title: KINDS.find(k => k.key === M.kind).title,
      state: {...formState(F), photo: pictures && P ? picData(P.full) : null,
              ...(M.kind === "tables" ? {marks: P?.marks || {}, boxes: P?.boxes || {}, mode: P?.mode || "scale", known: P?.known || 100,
                                         top_picture: F.top_picture || null, frame_picture: F.frame_picture || null} : {})}};
  }
  // The form as it opens is where a draft starts from; with one to carry on, its values are put in first
  async function formDraft(draft, id, apply) {
    if (draft) {
      const F = form(), st = draft.state;
      F.name = draft.name || "";
      try { await apply(F, st); } catch (e) { F.msg = errP(couldnt("open all of the draft", e)); }
    }
    M.draftId = id; M.draftSig = draftSig(); M.dirty = false;
  }
  const draftPhoto = async (st, open) => { if (st.photo) await open(dataBlob(st.photo)); };
  const within = (v, [lo, hi], was) => Number.isFinite(v) ? Math.max(lo, Math.min(hi, v)) : was;
  async function tablesApply(T, st) {
    const I = T.info, pts = o => Object.fromEntries(Object.entries(o || {}).filter(([, v]) => Array.isArray(v)));
    await draftPhoto(st, photoOpen);
    if (I.kinds.some(k => k.key === st.kind)) T.kind = st.kind;
    tbChosen();
    if (Object.hasOwn(tbKind().bases || TB_BASES, st.base)) T.base = st.base;
    for (const f of TB_MORE) if (tbKind()[f] && Object.hasOwn(tbKind()[f], st[f])) T[f] = st[f];
    for (const [f] of TB_FIELDS) T[f] = within(st[f], tbLimits(f), T[f]);
    T.price = within(st.price, I.price, T.price);
    if (typeof st.desc === "string") T.desc = st.desc;
    if (T.photo) Object.assign(T.photo, {marks: pts(st.marks), boxes: pts(st.boxes), known: within(st.known, [1, 1000], 100), mode: typeof st.mode === "string" ? st.mode : "scale"});
    for (const f of ["top", "frame"]) {
      if (typeof st[f + "_picture"] === "string") T[f + "_picture"] = st[f + "_picture"];
      if (st[f + "_finish"] === "photo" ? T[f + "_picture"] : I.finishes.some(x => x[0] === st[f + "_finish"])) T[f + "_finish"] = st[f + "_finish"];
    }
  }
  async function decorApply(D, st) {
    await draftPhoto(st, decorPhoto);
    const I = D.info;
    for (const [f, lim] of [["height", I.height], ["turn", [-360, 360]], ["detail", I.detail], ["smooth", [0, 3]], ["price", I.price]]) D[f] = within(st[f], lim, D[f]);
    if (typeof st.desc === "string") D.desc = st.desc;
    D.way = st.way === "model" && I.model.here && D.gpu !== false ? "model" : "turned";
    if (D.photo && Array.isArray(st.outline)) { D.outline = st.outline.filter(p => Array.isArray(p) && p.length === 2); D.closed = !!st.closed && D.outline.length > 2; }
    if (!st.photo && st.outline?.length) D.msg = say("The photo wasn't kept with this draft: open it again and draw round the thing.");
  }
  const draftSig = () => form() ? formSig(form()) : draftable() ? `${M.item.key}|${M.ver || 0}|${M.name}|${M.desc}|${M.cost}|${M.small}|${M.genetic}` : "";
  let draftT = 0, draftRun = null, draftSaid = false;
  // (8.44) a kept picture's data address as a file. Not fetch(): the page's own security rules refuse it for data
  // addresses, so from 8.37 a draft's photo and painting never came back.
  function dataBlob(url) {
    const [head, body] = url.split(","), bin = atob(body), out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return new Blob([out], {type: head.slice(5).split(";")[0]});
  }
  function picData(src) {   // (a picture as PNG where it's see-through anywhere, else a smaller JPEG)
    const cv = canvasOf(src.width, src.height), g = cv.getContext("2d");
    g.drawImage(src, 0, 0);
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    for (let i = 3; i < d.length; i += 4) if (d[i] < 255) return cv.toDataURL("image/png");
    return cv.toDataURL("image/jpeg", 0.9);
  }
  function draftOut(pictures = true) {
    if (form()) return formOut(pictures);
    const it = M.item, str = v => typeof v === "string" ? v.slice(0, 200) : "";
    return {kind: M.kind, only: M.only || "", item: {key: str(it.key), label: str(it.label), who: str(it.who), what: str(it.what), ...(it.sim ? {sim: str(it.sim)} : {})},
      name: str(M.name), title: str(KINDS.find(k => k.key === (M.only || M.kind))?.title),
      state: {recipes: JSON.parse(snap()), at: M.at, age: M.age, sex: M.sex, desc: str(M.desc), cost: M.cost, small: !!M.small, genetic: M.genetic,
              sizes: M.plan?.textures?.map(t => t.size?.slice() || null),
              pics: M.recipes.map(r => ({img: pictures && r.picture?.img ? picData(r.picture.img.full || r.picture.img) : null,
                                         ...(pictures && r.picture?.img?.real ? {real: picData(r.picture.img.real)} : {}),   // (2222: a picture's own writing, so Simlish can still be taken back)
                                         paint: r.paint ? r.paint.toDataURL("image/png") : null}))}};
  }
  // Keep it now (soon: after 2 s of no changes). Says once if it can't be kept; true when it's kept.
  async function keepDraft() {
    clearTimeout(draftT); draftT = 0;
    if (!draftable()) return true;
    const sig = draftSig();
    if (sig === M.draftSig) return true;
    if (draftRun) await draftRun.catch(() => {});
    draftRun = (async () => {
      let got;
      try { got = await api("/api/studio/make/draft/keep", {draft: draftOut(true), id: M.draftId || null}); }
      catch (e) {   // (too big with its pictures: kept without them, and said)
        got = await api("/api/studio/make/draft/keep", {draft: draftOut(false), id: M.draftId || null});
        if (!draftSaid) { draftSaid = true; toast("Your draft is kept without its pictures: they're too big to keep. Add them again when you carry on.", false, 9000); }
      }
      M.draftId = got.id; M.draftSig = sig; M.drafts = null;
    })();
    try { await draftRun; return true; }
    catch (e) { if (!draftSaid) { draftSaid = true; toast(`Couldn't keep a draft: ${stopped(why(e))} What you've made is only on this screen. Try again.`, true); } return false; }
    finally { draftRun = null; }
  }
  const draftSoon = () => { clearTimeout(draftT); if (draftable() && draftSig() !== M.draftSig) draftT = setTimeout(keepDraft, 2000); };
  const draftTick = () => { if (M.open && !draftT && draftable() && draftSig() !== M.draftSig) draftSoon(); };
  async function draftDone() {   // (in the game: the draft isn't needed any more)
    const id = M.draftId;
    M.draftId = null; M.draftSig = draftSig(); clearTimeout(draftT); draftT = 0; M.drafts = null;
    if (id) await api("/api/studio/make/draft/forget", {id}).catch(() => {});
  }
  async function loadDrafts() {
    try { M.drafts = (await api("/api/studio/make/drafts.json")).drafts || []; M.draftsErr = ""; }
    catch (e) { M.drafts = []; M.draftsErr = couldnt("list your drafts", e); }
  }
  function draftsList() {
    if (!M.drafts?.length && !M.draftsErr) return "";
    return `<h3 class="mk-h">Carry on</h3>${M.draftsErr ? errP(M.draftsErr) : ""}<ul class="sc-songs mk-drafts">${(M.drafts || []).map(d => d.error ? `<li><span class="hint">${esc(d.error)}</span> <button type="button" class="btn small" data-mk-draftdel="${d.id}">Delete</button></li>`
      : `<li><b>${esc(d.name || "Untitled")}</b> <span class="hint">${esc(d.title)} · ${esc(vDate(d.saved))}</span>`
        + ` <button type="button" class="btn small primary" data-mk-draft="${d.id}">Carry on</button> <button type="button" class="btn small" data-mk-draftdel="${d.id}" title="Deletes this draft; you can undo it">Delete</button></li>`).join("")}</ul>`;
  }
  async function draftOpen(id) {
    if (M.busy) return;
    let got;
    try { got = await api("/api/studio/make/draft", {id}); }
    catch (e) { M.msg = errP(couldnt("open the draft", e)); return draw(); }
    await openDraft(got.draft, id);
  }
  async function openDraft(d, id) {   // (a draft to carry on, or E14: something made, to change again)
    if (FORMS[d.kind]) { M.kind = d.kind; M.only = ""; M.item = null; M.plan = null; return d.kind === "tables" ? loadTables(d, id) : loadDecor(d, id); }
    M.kind = d.kind; M.only = d.only || ""; M.from = "game"; M.preset = null;
    await choose(d.item, {...d.state, name: d.name}, id);
  }
  async function draftApply(st) {   // (the draft's recipes, pictures and painting on the item just opened)
    const n = Math.min(M.recipes.length, (st.recipes || []).length);
    for (let k = 0; k < n; k++) {
      const r = Object.assign(fresh(), st.recipes[k] || {}), pic = st.pics?.[k] || {};
      r.paint = null;
      if (r.picture) {
        r.picture.img = null;
        try { if (pic.img) r.picture.img = await picture(dataBlob(pic.img)); if (r.picture.img && pic.real) { const was = await picture(dataBlob(pic.real)); r.picture.img.real = was.full || was; } } catch { r.picture.img = null; }
        if (!r.picture.img) r.picture = null;
      }
      if (pic.paint) {
        try {
          const bm = await createImageBitmap(dataBlob(pic.paint));
          r.paint = canvasOf(bm.width, bm.height); r.paint.getContext("2d").drawImage(bm, 0, 0); bm.close?.();
        } catch { r.paint = null; }
      }
      if (Array.isArray(r.areas)) {   // (E16: with what the plan says of each: its own colour and where it's worn)
        const now = M.plan?.textures[k]?.areas || [];
        // (1654: one made before its parts were told apart as they are now: the nearest of today's in colour, and where it lies)
        const like = a => {
          const far = b => Math.hypot(...b.lab.map((v, n) => v - a.lab[n])), in_ = now.filter(b => Math.min(a.to, b.to) - Math.max(a.from, b.from) > 0.5 * (b.to - b.from)), near = now.slice().sort((x, y) => far(x) - far(y))[0];
          return near && {own: near.own, where: in_.length > 1 ? "Top and bottom" : (in_[0] || near).where};
        };
        r.areas = r.areas.map(a => ({own: "#808080", where: "Part", ...(now.find(b => b.from === a.from && b.to === a.to && String(b.lab) === String(a.lab)) || like(a)), ...a}));
      }
      M.recipes[k] = r;
    }
    if (st.starts) M.recipes.forEach((r, k) => { r.start = st.starts[M.plan.textures[k].subset] || r.start; });   // (from a made item's recipe)
    if (st.even) M.recipes.forEach(r => { r.keep = false; r.colour = st.recipes[0].colour; });
    if (Array.isArray(st.sizes) && M.plan) M.plan.textures.forEach((t, k) => { if (Array.isArray(st.sizes[k])) t.size = st.sizes[k].slice(0, 2); });
    M.at = Math.max(0, Math.min(M.recipes.length - 1, +st.at || 0));
    if ((M.plan.ages || []).includes(st.age)) M.age = st.age;
    if (st.sex === "f" || st.sex === "m") M.sex = st.sex;
    if (typeof st.desc === "string") M.desc = st.desc;
    if (Number.isFinite(st.cost)) M.cost = st.cost;
    M.small = st.small !== false;
    if (typeof st.genetic === "string") M.genetic = st.genetic;
  }
