  // ---------------------------------------------------------------- New Sim, with no photo (2 Jan 2027, N1, N2, N4)
  // (N4) Wider sliders: off to start with. A slider at 100 is 1 in the game's units; Create-a-Sim's own go to 1.5. Ticked, each end goes as
  // far as the face still holds together (the server's slider_reach; EXPRESSION_REACH for Scene's own, drawn and looked at the same way).
  // A value already past the range shown keeps its place: the slider is made long enough for it, so unticking never moves a face.
  const wideOn = () => !!store.get("scWideSliders", false);
  const setWide = on => store.set("scWideSliders", !!on);
  const EXPRESSION_REACH = {brow: [-2, 1.5], eye: [-1.5, 1], corner: [-2, 1.5], jaw: [-1, 2], lips: [-1, 2], cheek: [-1.5, 2], nose: [-2, 1]};
  const rangeOf = (reach, v = 0) => {
    const [lo, hi] = wideOn() && reach || [-1, 1], to5 = (x, up) => 5 * (up ? Math.ceil : Math.floor)(Math.round(x * 1e4) / 500);
    return `min="${Math.min(Math.round(lo * 100), to5(v, false))}" max="${Math.max(Math.round(hi * 100), to5(v, true))}" step="5"`;
  };
  const wideHtml = (id, dis) => `<label class="sc-check" title="As far as each slider still looks right, up to twice"><input type="checkbox" id="${id}"${wideOn() ? " checked" : ""}${dis ? " disabled" : ""}> Wider sliders</label>`;
  const faceSlidersHtml = (sp, grp) => {
    const reach = S.photoReach || {}, names = Object.keys(reach), here = SLIDER_GROUPS.find(g => g[0] === grp)?.[2] || /x^/;
    return `<div class="sc-phsliders">${names.filter(n => here.test(n.replace(/^uumod/, ""))).map(n =>
      field(esc(sliderLabel(n)), `<input type="range" ${rangeOf(reach[n], sp.fit[n])} data-ph-slider="${n}" value="${Math.round(100 * (sp.fit[n] || 0))}">`)).join("")}</div>` + wideHtml("scPhWide");
  };

  // (N1) a Sim from nothing: the photo window with no photo in it. Its left column is where they start: sex, age, a plain face or one of
  // the game's (the face templates, which the face then mixes with the sliders), or a random one.
  const START_FACES = ["Heart", "Cara", "Caus", "Cban", "Ccel", "Ceth", "Cind", "Cino", "Cmas", "Cmay", "Cmed", "Cper", "Cpla", "Cpol", "Csla", "Cteu",
                       "Eafr", "Easi", "Ecer", "Eeas", "Eelf", "Eeng", "Emed", "Erus", "Este", "Etge"];
  const NEW_SIM = {name: "New Sim", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", style: "", outfit: "", v: 2};
  const blankName = ph => ph.made ? "New Sim" : "A photo Sim";
  const newSim = (from = null, copy = null) => photoDialog({...NEW_SIM, ...(from || {}), fit: {...(from?.fit || {})}}, true, copy);   // (copy: {name, lost, own, plain}, for one copied from a Sim)
  const newSimStart = ph => { ph.made = true; ph.untouched = photoKey(ph); };   // (closed as it opened, nothing is asked)
  const fromPhoto = ({spec: s, src}) => !!(src || s?.photo || s?.photos?.length || s?.codes);   // (the photo, or the colours read from it when it isn't kept)
  const startOf = ({fit, shape}) => { const t = START_FACES.filter(k => fit[k] > 0); return shape || t.length > 1 ? null : t[0] || ""; };
  const newSimHtml = ph => `<div id="scNwBox" inert>${copySaid(ph)}<div class="sc-mvrow">`
    + field("Sex", `<select id="scNwSex"><option value="f">Female</option><option value="m"${ph.spec.sex === "m" ? " selected" : ""}>Male</option></select>`)
    + field("Age", `<select id="scNwAge">${PHOTO_AGES.map(a => `<option${a === ph.age ? " selected" : ""}>${a}</option>`).join("")}</select>`) + `</div>`
    + `<div class="sc-tools"><button type="button" class="btn small" id="scNwFace" title="Another face, in the range Sims in the game have">Random face</button>`
    + `<button type="button" class="btn small" id="scNwAll" title="A random face, skin, eyes and hair colour">Random Sim</button>`
    + (!ph.made ? "" : `<button type="button" class="btn small" id="scNwCopy" title="Start from a Sim in your game">${ph.copy ? "Copy another Sim…" : "Copy a Sim…"}</button>`) + `</div>`
    + `<p class="sc-nwhead" id="scNwHead">${ph.copy || !ph.made ? "Or start from a face" : "Start from a face"}</p>`
    + `<div class="sc-nwfaces" id="scNwFaces" role="group" aria-labelledby="scNwHead">${["", ...START_FACES].map((k, n) =>
        `<button type="button" class="sc-nwface" data-nw-face="${k}" aria-pressed="false" title="${n ? `Face ${n}` : "Plain face"}" aria-label="${n ? `Face ${n}` : "Plain face"}"><span aria-hidden="true">${n || "Plain"}</span></button>`).join("")}</div>`
    + `<div class="sc-tools"><button type="button" class="btn small" id="scNwBack" hidden>Put the last face back</button></div>`
    + `<p class="hint">Change anything about them on the right.</p></div>`;
  const gaussOf = (m, sd) => m + sd * Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());
  // a random face: one of the game's faces part of the way, and every slider as far as real Sims' go, never past 1
  function randomFit(sex) {
    const fit = {}, t = START_FACES[Math.floor(Math.random() * START_FACES.length)];
    fit[t] = Math.round(100 * Math.random()) / 100;
    for (const [k, [m, sd]] of Object.entries(S.photoSpread?.[sex] || {})) {
      const v = Math.max(-1, Math.min(1, gaussOf(m, sd)));
      if (Math.abs(v) >= 0.075) fit[k] = Math.round(100 * v) / 100;
    }
    return fit;
  }
  const facePics = new Map();   // ("sex|age|skin|face": its picture, while Scene is open)
  async function startPics(ph, box) {
    const run = ph.picRun = (ph.picRun || 0) + 1, sp = ph.spec, tone = sp.skin ? 2 : sp.tone;
    for (const b of box.querySelectorAll("[data-nw-face]")) {
      const key = [sp.sex, ph.age, tone, b.dataset.nwFace].join("|");
      if (!facePics.has(key)) {
        try {
          const spec = {...NEW_SIM, sex: sp.sex, tone, fit: b.dataset.nwFace ? {[b.dataset.nwFace]: 1} : {}};
          const got = await api(`/api/studio/photo/face.json?view=face&lists=0&hood=${encodeURIComponent(S.scene.hood)}&age=${ph.age}&spec=${encodeURIComponent(JSON.stringify(spec))}`);
          if (!got?.face) return;
          facePics.set(key, (await drawHead(got.face, 96, {hair: true, asSeen: true, turn: [0.3, 0], frame: 0.62})).cv.toDataURL("image/jpeg", 0.85));
        } catch (er) { console.warn("a starting face's picture:", er); return; }   // (they keep their numbers)
      }
      if (ph.picRun !== run || !b.isConnected) return;
      b.innerHTML = `<img alt="" src="${facePics.get(key)}">`;
    }
  }
  function newSimWire(ph, box, {settings, show, mainBtn}) {
    const el = id => box.querySelector("#" + id);
    const mark = () => {
      const on = startOf(ph.spec);
      box.querySelectorAll("[data-nw-face]").forEach(b => { const yes = b.dataset.nwFace === on; b.classList.toggle("on", yes); b.setAttribute("aria-pressed", yes); });
      el("scNwBack").hidden = !ph.fitWas;
    };
    const wear = fit => { ph.fitWas = {fit: ph.spec.fit, shape: ph.spec.shape}; ph.spec.fit = fit; delete ph.spec.shape; mark(); settings(); show(); mainBtn(); };   // (a whole new face: a copied Sim's own shape goes with the old one)
    if (el("scNwCopy")) el("scNwCopy").onclick = copyInstead;
    el("scNwFaces").onclick = e => { const b = e.target.closest("[data-nw-face]"); if (b) wear(b.dataset.nwFace ? {[b.dataset.nwFace]: 1} : {}); };
    el("scNwFace").onclick = () => wear(randomFit(ph.spec.sex));
    el("scNwAll").onclick = () => {
      const any = list => list[Math.floor(Math.random() * list.length)], sp = ph.spec;
      for (const k of ["skin", "eyeg", "hairg", "style", "sname"]) delete sp[k];
      const was = sp.tone; sp.tone = any(TONES)[0]; sp.eye = any(EYES)[0]; sp.hair = any(HAIRS)[0]; sp.brow = any(BROWS)[0];
      wear(randomFit(sp.sex));
      if (was !== sp.tone) startPics(ph, box);
    };
    el("scNwBack").onclick = () => { const was = ph.fitWas; ph.fitWas = null; ph.spec.fit = was.fit; if (was.shape) ph.spec.shape = was.shape; mark(); settings(); show(); mainBtn(); el("scNwFace").focus(); };
    el("scNwSex").onchange = e => {   // (hair, clothes and the rest are made for one sex: they start again from the game's choice)
      const {name, fit, tone, skin, eye, eyeg, hair, hairg, brow, v, body, shape, age} = ph.spec;
      ph.spec = {name, sex: e.target.value, fit, tone, eye, brow, hair, v, style: "", outfit: "", ...(skin ? {skin} : {}), ...(eyeg ? {eyeg} : {}), ...(hairg ? {hairg} : {}), ...(body ? {body} : {}), ...(shape ? {shape} : {}), ...(age ? {age} : {})};
      ph.accOn = false; ph.styles = ph.outfits = null;
      settings(); show(); mainBtn(); startPics(ph, box);
    };
    el("scNwAge").onchange = e => { ph.age = e.target.value; if (ph.age === "Adult") delete ph.spec.age; else ph.spec.age = ph.age; settings(); show(); mainBtn(); startPics(ph, box); };
    el("scNwBox").inert = false;   // (until the sliders are here, over a minute on a busy PC, a press would do nothing)
    mark(); startPics(ph, box);
  }
