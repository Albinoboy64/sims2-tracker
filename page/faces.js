/* ================= Faces =================
   Any Sim or pet as the game saved them, made by the same server code as the parents beside Babies' children and
   drawn by the same viewer (f3dView), with the same outfit, expression and pose
   menus. Every life stage since 7.74. One Sim, a second beside them, or their whole household; each set of Sims
   keeps its own state (panel.f3dKeep), so going back and forth loses nothing. (Part 7: two Sims' children are in
   Babies only, through Their children; Studio's shell.js adds Pose in Scene beside it.) */
const F3D_AGES = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"];   // (every life stage since 7.74)
const f3dAble = s => !s.dead && !s.gone && F3D_AGES.includes(s.age);
/* (8.37, item 15) Faces opens on the last Sim looked at here, or the first in the household that's up next. */
function facesFirst(sims) {
  const last = store.get("facesLast", {})?.[current];
  if (last && sims.has(last) && (sims.get(last).species || f3dAble(sims.get(last)))) return last;
  const nx = famById(rot().up_next), all = simsByGuid();
  return (nx?.members || []).map(g => all.get(g)).find(x => x && f3dAble(x))?.guid || "";
}
function renderFacesPanel() {
  const pets = (data.pets || []).filter(p => !p.dead && !p.gone && (p.first || p.last));   // (7.75) pets too, as saved
  const all = new Map([...simsByGuid(), ...pets.map(p => [p.guid, p])]);
  if (!panel.a && !panel.facesChose) panel.a = panel.own = facesFirst(all);   // (own: the tracker's pick, see looking.js)
  if (panel.a && all.has(panel.a)) store.set("facesLast", {...(store.get("facesLast", {}) || {}), [current]: panel.a});
  const sims = all, A = sims.get(panel.a || ""), B = panel.b ? sims.get(panel.b) : null;
  // an old link to "Their children" (3D faces' second mode until Part 7): that's Babies now
  if (panel.mode === "kids" && A && B && !A.species && !B.species) return openPanel({kind: "baby", a: A.guid, b: B.guid});
  // (7.76) the Sim's whole household: everyone living in it, the Sim first (pets aren't posed)
  const family = A && !A.species && A.playable && A.family_id ? data.sims.filter(x => x.family_id === A.family_id && f3dAble(x)) : [];
  const household = panel.hh && family.length > 1 ? [A, ...family.filter(x => x.guid !== A.guid)] : null;
  const people = household || [A, B].filter(Boolean);
  const key = household ? "hh:" + people.map(x => x.guid).join() : [A?.guid || "", B?.guid || ""].join();
  const want = "faces:" + key, prev = panel.f3d;
  panel.f3dKeep ||= {};
  if (prev && prev.pair !== want) { panel.f3dKeep[prev.pair] = prev; panel.f3d = panel.f3dKeep[want] || null; }
  if (!panel.f3d) panel.f3d = {pair: want, outfit: prev?.outfit || "everyday", pose: prev?.pose || "", expr: prev?.expr || "", oseed: 0};
  const st = panel.f3d;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("eye")}</span><div class="d-title"><h2 id="dName">Faces</h2>`
    + `<p>Any Sim or pet as the game saved them. Drag a face to turn it.</p></div>` + closeBtn;
  $("#dActions").innerHTML = ""; setTabs([]);
  const able = data.sims.filter(f3dAble).sort((x, y) => (y.playable - x.playable) || fullName(x).localeCompare(fullName(y)));
  const opts = (sel, none) => (none ? `<option value="">${none}</option>` : `<option value="" disabled${sel ? "" : " selected"}>Choose a Sim</option>`)
    + `<optgroup label="In your households">` + able.filter(x => x.playable).map(x => `<option value="${x.guid}"${x.guid === sel ? " selected" : ""}>${esc(fullName(x))} · ${esc(x.age)}</option>`).join("") + `</optgroup>`
    + `<optgroup label="Townies &amp; other Sims">` + able.filter(x => !x.playable).map(x => `<option value="${x.guid}"${x.guid === sel ? " selected" : ""}>${esc(fullName(x))} · ${esc(x.age)}</option>`).join("") + `</optgroup>`
    + (pets.length ? `<optgroup label="Pets">` + pets.map(x => `<option value="${x.guid}"${x.guid === sel ? " selected" : ""}>${esc(x.first || fullName(x))} · ${esc(petKind(x))}</option>`).join("") + `</optgroup>` : "");
  const d = st.data, sims3 = people.some(x => !x.species);
  // Their children: only for two Sims (not pets, not a whole household); otherwise it says why
  const whyNot = !A ? "" : household ? "Turn off Whole household and choose one Sim beside them"
    : !B ? "Choose a second Sim under Beside them first"
    : A.species || B.species ? "Only two Sims can have children together"
    : !A.genes?.hair || !B.genes?.hair ? `The save has no genes for ${(A.genes?.hair ? B : A).first}` : "";
  const more = store.get("f3dMore", false);
  const field = (label, html) => `<div class="f3d-field"><span>${label}</span>${html}</div>`;
  $("#dBody").innerHTML = `<div class="baby-pick faces-pick"><label>Sim <select id="facesA">${opts(A?.guid)}</select></label>`
    + (household ? `<div class="faces-hh"><span>With their household: ${esc(people.slice(1).map(x => x.first).join(", "))}</span></div>`
      : `<label>Beside them (optional) <select id="facesB">${opts(B?.guid, "Nobody")}</select></label>`)
    + `</div>`
    + (A ? `<div class="faces-acts">`
      + (family.length > 1 ? `<button type="button" class="btn small" id="facesHH" aria-pressed="${!!household}" title="Everyone living in ${esc(A.first)}'s household">Whole household</button>` : "")
      + `<span class="faces-go" id="facesGo"><button type="button" class="btn small" id="facesKids"${whyNot ? ` aria-disabled="true"` : ""} title="${esc(whyNot) || `${esc(A.first)} and ${esc(B.first)}'s possible children, in Babies`}">Their children</button></span></div>` : "")
    + (!A ? `<p class="hint">Choose a Sim to see their face in 3D.</p>`
      : `<section class="f3d-hero faces-card" aria-label="Faces">`
        + `<div class="faces-pics"><div id="f3dOut">${st.msg ? f3dErrHtml(people.length > 1 ? "make the faces" : "make the face", st.msg, "facesAgain") : ""}</div><div id="f3dProg"></div></div>`
        + (d ? `<div class="faces-tools">`
            + (sims3 ? field("Clothes", `<span class="f3d-outfit">${f3dOutfitSel(st)}<button class="btn small" id="f3dDress" type="button" title="Other outfits of the same kind, then their own again">Other outfits</button>${st.oseed ? `<button class="btn small" id="f3dOwn" type="button" title="The outfit saved in the game">Their own</button>` : ""}</span>`)
              + field("Expression", f3dExprSel(st)) + field("Head", f3dPoseSel(st)) : "")
            + `<div class="faces-btns"><button class="btn small" type="button" id="f3dSave" title="Save these faces as one picture in Windows' Downloads folder">Save picture</button>`
            + `<button class="btn small f3d-more-btn" id="f3dMoreBtn" type="button" aria-expanded="${more}" aria-controls="f3dMoreBox">More <span aria-hidden="true">▾</span></button></div>`
            + `<div class="f3d-more" id="f3dMoreBox"${more ? "" : " hidden"}>`
            + (sims3 ? field("Face animation", `<select id="facesAnim"><option value="">Still</option>${F3D_FACE_ANIMS.map(([k, t]) => `<option value="${k}"${k === st.anim ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`) : "") + `<div class="f3d-bar">`
            + (sims3 ? `<button class="btn small" id="f3dCas" type="button" aria-pressed="${store.get("f3dCas", false)}" title="Faces as Create-a-Sim's camera and lights show them">Create-a-Sim view</button>` : "")
            + `<button class="btn small" id="f3dReal" type="button" aria-pressed="${store.get("f3dReal", false)}" title="Every age at its real size, as in the game">Real sizes</button></div></div>`
            + `</div>` : "")
        + `</section>${window.Studio ? `<p class="hint faces-big-hint">To see them close up, head to toe or moving, press Pose in Scene or double-click a face.</p>` : ""}`);
  simFinder($("#facesA")); simFinder($("#facesB"));
  $("#facesA").onchange = e => { panel.a = e.target.value; panel.facesChose = true; if (panel.b === panel.a) panel.b = ""; keepFocus(renderPanel); };
  $("#facesB") && ($("#facesB").onchange = e => { panel.b = e.target.value === panel.a ? "" : e.target.value; keepFocus(renderPanel); });
  $("#facesHH") && ($("#facesHH").onclick = () => { f3dCloseViews(); panel.hh = !household; keepFocus(renderPanel); });
  if (!A) return;
  $("#facesKids").onclick = () => whyNot ? toast(whyNot + ".") : openPanel({kind: "baby", a: A.guid, b: B.guid});
  $("#facesAgain") && ($("#facesAgain").onclick = () => { st.msg = ""; renderPanel(); });
  $("#f3dMoreBtn") && ($("#f3dMoreBtn").onclick = e => {
    const open = e.currentTarget.getAttribute("aria-expanded") !== "true";
    e.currentTarget.setAttribute("aria-expanded", String(open)); $("#f3dMoreBox").hidden = !open; store.set("f3dMore", open);
  });
  if (d) {
    $("#f3dOutfit") && ($("#f3dOutfit").onchange = e => { st.outfit = e.target.value; st.oseed = 0; facesLoad(people); });
    $("#f3dDress") && ($("#f3dDress").onclick = () => { st.oseed = nextOutfit(st.oseed); facesLoad(people); });
    $("#f3dOwn") && ($("#f3dOwn").onclick = () => { st.oseed = 0; facesLoad(people); });
    $("#f3dPose") && ($("#f3dPose").onchange = e => { st.pose = e.target.value; facesLoad(people); });
    $("#f3dExpr") && ($("#f3dExpr").onchange = e => { st.expr = e.target.value; f3dExpress(); });
    $("#facesAnim") && ($("#facesAnim").onchange = e => { st.anim = e.target.value; facesMove(people); });
    $("#f3dReal").onclick = () => { store.set("f3dReal", !store.get("f3dReal", false)); renderPanel(); };
    $("#f3dCas") && ($("#f3dCas").onclick = () => { store.set("f3dCas", !store.get("f3dCas", false)); renderPanel(); });
    $("#f3dSave").onclick = () => facesSave($("#f3dOut"), people);
    facesShow(d, people);
  } else if (!st.busy && !st.msg) facesLoad(people);
  if (st.busy) f3dBar(st.pct || 0, st.text || "");
}
/* (Phase 5, D17) wait until the game's 3D files are read: the first time takes a few minutes, at most 10. Faces,
   Babies, Scene and Make for the game all wait here. stillWanted() false stops quietly (an error with no words);
   onStatus(s) is called with each answer while waiting. Returns the first answer (firstUse: its state isn't ready). */
async function face3dReady(stillWanted = () => true, onStatus = null) {
  const first = await api("/api/face3d/status?retry=1");
  if (first.error) throw new Error(first.error);
  for (let t0 = Date.now(), s = first; s.state !== "ready";) {
    if (!stillWanted()) throw new Error("");
    if (Date.now() - t0 > 10 * 60e3) throw new Error("reading the game's 3D files is taking too long");
    onStatus?.(s);
    await new Promise(r => setTimeout(r, 700));
    s = await api("/api/face3d/status");
    if (s.error) throw new Error(s.error);
  }
  return first;
}
/* (8.35) A 3D error in the words rule's form (never "Couldn't …: couldn't …"), with Try again; when the game's install
   can't be found, a way to Settings' game folders as well. */
const F3D_NO_GAME = /can.t find where The Sims 2 is installed/i;
function f3dErrHtml(what, msg, againId) {
  return `<p class="hint" role="alert">${esc(couldnt(what, msg).replace(/ Try again\.$/, ""))} `
    + (F3D_NO_GAME.test(msg) ? `<button class="btn small" type="button" data-set-games>Game folders</button> ` : "")
    + `<button class="btn small" id="${againId}" type="button">Try again</button></p>`;
}
async function facesLoad(who) {   // who: the Sims (or pets) shown, in order
  const st = panel.f3d;
  if (st.busy) { st.again = true; return; }   // (8.35) a change made while they're made is made once they're done, as Babies does
  st.busy = true; st.msg = "";
  const show = (pct, text) => { st.pct = pct; st.text = text; if (panel?.f3d === st) f3dBar(pct, text); };
  show(1, "Starting");
  try {
    // the very first time the game's 3D files are read once: said from the first answer on (8.35), not only afterwards
    st.firstUse = (await face3dReady(() => panel?.f3d === st, s => { st.firstUse = true; if (s.progress) { const g = progOf(s.progress); show(g.pct, g.text); } })).state !== "ready";
    const q = new URLSearchParams({outfit: st.outfit || "everyday", oseed: st.oseed || 0, pose: st.pose || ""});
    const faces = [];
    for (const [i, x] of who.entries()) {
      show(30 + 65 * i / who.length, `Making ${x.first}'s face`);
      const r = await api(`/api/face3d/${encodeURIComponent(current)}/${x.guid}.json?${q}`);
      if (r.error) throw new Error(who.length > 1 ? `for ${x.first}, ${errReason(r.error)}` : r.error);
      faces.push(r);
    }
    st.firstUse = false;
    const pad = list => list.length > 1 ? list : [...list, null];   // (one Sim: the second place empty, as before)
    st.data = {parents: pad(faces.map(f => f.face)), stages: [], portrait: faces[0].portrait, who,
               expressions: faces.find(f => Object.keys(f.expressions || {}).length)?.expressions || faces[0].expressions, poses: faces[0].poses, outfit: faces[0].outfit};
  } catch (e) { st.msg = e?.message === "" ? "" : e?.message || "the tracker didn't answer"; st.data = null; }   // (8.35) "": left (another Sim chosen), not an error
  st.busy = false;
  if (st.again && panel?.f3d === st) { st.again = false; st.msg = ""; return facesLoad(who); }
  if (panel?.f3d === st) renderPanel();
}
/* (Phase 5, P16) A face drawn without the Sim's own custom hair or clothes because the part isn't in the game or
   Downloads (face3d's missing_cc): in words, for under the face. With name, a sentence about that Sim (Babies). */
function f3dMissingText(x, face, name = false) {
  const m = isBaby(x) ? [] : face?.missing_cc || [];   // (a baby's clothes aren't drawn at all: BABY_HEAD)
  if (!m.length || !x || x.species) return "";
  const what = m.length > 1 ? "hair and clothes" : m[0], theirs = x.gender === "Female" ? "hers" : x.gender === "Male" ? "his" : "theirs";
  return `${name ? `${x.first} is drawn` : "Drawn"} with the game's own ${what}: ${theirs} ${what === "hair" ? "is" : "are"} missing from Downloads.`;
}
/* (plan 254) Other outfits goes through the game's outfits of that kind one at a time, then their own again. The numbers
   start past the ones an older version kept in scenes, so those Sims keep the clothes they were saved in. */
const OTHER_OUTFIT = 1e9;
const nextOutfit = n => n >= OTHER_OUTFIT && n < 2 * OTHER_OUTFIT - 1 ? n + 1 : OTHER_OUTFIT;
/* What couldn't be as asked, under the face: nothing saved of that kind, or no others in the game. */
function f3dOutfitNote(x, face, kind) {
  const what = (F3D_OUTFITS.find(([k]) => k === kind)?.[1] || "").toLowerCase();
  return face?.outfit_note === "everyday" ? `${x.first} has no ${what} saved, so these are their everyday clothes.`
    : face?.outfit_note === "same" ? `${x.first} wears their everyday clothes as ${what}.`
    : face?.outfit_note === "no others" ? `The game has no other ${what} for ${x.first}.` : "";
}
/* (plan 255) A baby is drawn as a head only on this page; Scene has their whole body. */
const isBaby = x => x?.age === "Baby" && !x.species;
const BABY_HEAD = "Only a baby's head is drawn here. Add them to a scene to see them whole.";
const f3dMissingLink = `<button class="btn link small" type="button" data-sims-cc-open title="In the Downloads check">Sims' missing custom content</button>`;
function facesShow(d, who) {
  F3D_LOOK = d.portrait?.lights?.length ? d.portrait : F3D_GAME_LOOK;
  const out = $("#f3dOut");
  const words = x => x.species ? petKind(x) : [genesText(x), x.age === "Elder" ? "hair grey with age" : ""].filter(Boolean).join(" · ");
  out.innerHTML = `<div class="f3d-tree"><div class="f3d-par faces-row" role="group" aria-label="Their faces">` + who.map((x, i) =>
      `<figure><canvas width="264" height="320" data-f3dp="${i}" aria-label="${esc(x.first)}, from their saved face"></canvas>`
      + `<figcaption><b>${esc(fullName(x))}</b><br>${esc(words(x))}`
      + (f3dMissingText(x, d.parents[i]) ? `<span class="f3d-miss hint">${esc(f3dMissingText(x, d.parents[i]))} ${f3dMissingLink}</span>` : "")
      + (isBaby(x) ? `<span class="f3d-miss hint">${BABY_HEAD}</span>` : "")
      + (f3dOutfitNote(x, d.parents[i], d.outfit) ? `<span class="f3d-miss hint">${esc(f3dOutfitNote(x, d.parents[i], d.outfit))}</span>` : "")
      + `</figcaption></figure>`).join("") + `</div></div>`;
  const ref = f3dRef(d);
  for (const v of f3dViews) try { v.close(); } catch {}
  const views = f3dViews = [...out.querySelectorAll("canvas[data-f3dp]")].map(c => f3dView(c, d.parents[+c.dataset.f3dp], ref));
  f3dExpress();
  if (panel.f3d?.anim) facesMove(who);
  // (E39) close up, head to toe and moving are Scene's: a double-click or Enter opens that Sim there
  f3dTurning(out, views, c => window.Studio?.scene({guids: [who[+c.dataset.f3dp].guid]}), window.Studio ? "Enter opens them in Scene" : "");
}
/* (1364) The game's face animation chosen, played on every Sim's face here; none, and they're still again. */
async function facesMove(who) {
  const st = panel?.f3d, key = st?.anim || "", views = f3dViews;
  const got = key ? await f3dFaceAnim(key) : null;
  if (st !== panel?.f3d || (st.anim || "") !== key || views !== f3dViews) return;
  if (key && (!got || got.error)) { st.anim = ""; if ($("#facesAnim")) $("#facesAnim").value = ""; return toast(couldnt("play the face animation", got?.error || "the tracker didn't answer"), true); }
  views.forEach((v, i) => v && who[i] && !who[i].species && v.playFace(got));
}
/* Dragging any face turns them all, and so do the left and right arrow keys on a face (Part 7); a double-click or
   Enter opens that face bigger (big): the bigger view in Babies, Scene in Faces (said: what the keys do, for a reader). */
function f3dTurning(out, views, big, said = "Enter shows it bigger") {
  let yaw = 0, drag = null;
  const redraw = () => views.forEach(v => v && v.draw(yaw));
  out.querySelectorAll("canvas").forEach(c => {
    c.tabIndex = 0;
    c.setAttribute("aria-label", c.getAttribute("aria-label") + ". The left and right arrow keys turn it" + (said ? ", " + said : ""));
    c.onpointerdown = e => { drag = e.clientX; c.setPointerCapture(e.pointerId); };
    c.onpointermove = e => { if (drag === null) return; yaw = f3dWrap(yaw + (e.clientX - drag) * 0.012); drag = e.clientX; redraw(); };
    c.ondblclick = () => big(c);
    c.onpointerup = c.onpointercancel = () => { drag = null; };
    c.onkeydown = e => {
      const by = {ArrowLeft: -0.15, ArrowRight: 0.15}[e.key];
      if (by) { e.preventDefault(); yaw = f3dWrap(yaw + by); redraw(); }
      else if (e.key === "Enter") { e.preventDefault(); big(c); }
    };
  });
}
/* Faces' Save picture: every face shown, side by side with their names, as one picture in the Downloads folder. */
function facesSave(out, who) {
  const pics = [...out.querySelectorAll("canvas[data-f3dp]")];
  if (!pics.length) return;
  const w = 396, h = 480, pad = 16;
  const cv = document.createElement("canvas");
  cv.width = pad + pics.length * (w + pad); cv.height = 44 + h + 40;
  const c = cv.getContext("2d");
  c.fillStyle = "#ffffff"; c.fillRect(0, 0, cv.width, cv.height);
  c.fillStyle = "#56645b"; c.font = "14px Segoe UI, system-ui, sans-serif";
  c.fillText("Made with Sims 2 Tracker", pad, 28);
  pics.forEach((p, i) => {
    const x = pad + i * (w + pad), y = 44, s = who[+p.dataset.f3dp];
    c.drawImage(p, x, y, w, h);
    c.fillStyle = "#1c2620"; c.font = "600 15px Segoe UI, system-ui, sans-serif"; c.fillText(s.species ? s.first || fullName(s) : fullName(s), x + 4, y + h + 22);
  });
  const names = who.map(s => s.first).filter(Boolean);
  cv.toBlob(blob => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${names.length > 2 ? names[0] + "'s household" : names.join(" and ")} faces.png`.replace(/[^\p{L}\p{N} .'-]/gu, "");
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    toast("Saved to Windows' Downloads folder");
  });
}
/* The bigger view's body poses (face3d.STANCES), in the order offered. */
const F3D_STANCES = {stand: "Standing", relaxed: "Relaxed", neat: "Neat", nice: "Nice", shy: "Shy", serious: "Serious", lazy: "Lazy",
  sloppy: "Sloppy", mean: "Mean", active: "Active", waving: "Waving", thumbsup: "Thumbs up", tadah: "Ta-dah", photo1: "Photo pose 1", photo2: "Photo pose 2", photo3: "Photo pose 3",
  photo4: "Photo pose 4", photo5: "Photo pose 5", photo6: "Photo pose 6", photo7: "Photo pose 7", photo8: "Photo pose 8",
  sit: "Sitting", down: "Lying down", sleep: "Asleep"};   // (the last three: pets' poses, face3d.PET_STANCES)
/* The game's face animations (face3d.FACE_ANIMS), and each one asked for once. */
const F3D_FACE_ANIMS = [["natural", "Natural, blinking"], ["swallow", "Natural, swallowing"], ["happy", "Happy, blinking"],
  ["veryhappy", "Very happy"], ["sad", "Sad, blinking"], ["verysad", "Very sad"], ["surprisenu", "Surprised"], ["disgust", "Disgusted"],   // (1473: the still ones say held where the moving one has the same name)
  ...["smile", "laugh", "kiss", "winkl", "pout", "tired", "interested", "surprise", "embarrassedsmile", "anger", "confused", "disgusted",
      "embarrassed", "fear", "frown", "horror", "sorrow", "yelling"].map(e => ["pose-" + e, {winkl: "Wink", embarrassedsmile: "Embarrassed smile", surprise: "Surprised, held", disgusted: "Disgusted, held"}[e] || e[0].toUpperCase() + e.slice(1)])];
const F3D_FACE_GOT = new Map();
async function f3dFaceAnim(key) {
  if (!F3D_FACE_GOT.has(key)) {
    const got = await api(`/api/face3d/faceanim/${key}.json`).catch(e => ({error: e.message}));
    if (got?.error) return got;
    F3D_FACE_GOT.set(key, got);
  }
  return F3D_FACE_GOT.get(key);
}
/* The bigger view's animations (face3d.ANIMS), in the order offered. */
const F3D_ANIMS = {cheer: "Cheer", clap: "Clap", fistpump: "Fist pump", shrug: "Shrug",
  yawn: "Yawn", sad: "Sad", cry: "Cry", dance1: "Dance, arms up", dance2: "Dance, shoulders", dance3: "Dance, arm swing", jacks: "Jumping jacks",
  stretch: "Side stretch", breathe: "Breathe", lookaround: "Look around", casstretch: "Stretch and sigh", tapfoot: "Tap foot",
  elbow: "Rub an elbow", hand: "Rub a hand", knee: "Rub a knee", neck: "Ease a stiff neck",
  // pets' animations (face3d.PET_ANIMS)
  sitbreathe: "Sit and breathe", pant: "Pant", wait1: "Waiting 1", wait2: "Waiting 2", wait3: "Waiting 3", wait4: "Waiting 4", playful: "Playful",
  growl: "Growl", whine: "Whine", attention: "Ask for attention", meow: "Meow", hiss: "Hiss", jump: "Jump", groom: "Groom", scratch: "Scratch"};
/* A turn kept between -pi and pi, so the faces turn all the way round and keep going. */
const f3dWrap = a => ((a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
/* The chosen expression on every face shown (the family tree and the bigger view), straight away. */
let f3dViews = [];
/* Each 3D face holds a WebGL context and the browser allows only about 16: the old ones are let go before new
   ones are drawn, and when the panel closes or moves on from Faces or Babies. */
function f3dCloseViews() {
  for (const v of f3dViews) try { v.close(); } catch {}
  f3dViews = [];
  f3dTexIdle();
}
let f3dTexTimer = 0;
function f3dTexIdle() {   // the decoded textures (up to about 160 MB) go after 10 minutes without 3D faces
  clearTimeout(f3dTexTimer);
  f3dTexTimer = setTimeout(() => { if (!f3dViews.length) F3D_TEX.clear(); }, 10 * 60e3);
}
function f3dExpress() {
  const st = panel?.f3d, pose = st?.expr ? st.data?.expressions?.[st.expr] || null : null;
  for (const v of [...f3dViews, f3dBigView]) if (v) { v.express(pose); v.draw(v.yaw, v.tilt, v.zoom, v.lift); }
}
function f3dShow(d, A, B) {
  F3D_LOOK = d.portrait?.lights?.length ? d.portrait : F3D_GAME_LOOK;
  const out = $("#f3dOut"), who = {A: A.first, B: B.first, both: "both"};
  const by = {};
  for (const [r, w] of Object.entries(d.regions)) (by[w] ||= []).push(r);
  const reg = ["A", "B", "both"].filter(w => by[w]).map(w => `<div class="from"><b>${w === "both" ? "A mix of both" : "From " + esc(who[w])}:</b> ${esc(by[w].join(", "))}</div>`).join("");
  const nogenes = x => x.no_genes ? "passes on no genes" : "";
  const role = i => [d.parent1 === "AB"[i] ? "Carries the baby" : "", nogenes([A, B][i])].filter(Boolean).join(" · ").replace(/^./, c => c.toUpperCase());
  const big = (key, label) => `<button type="button" class="f3d-zoom" data-f3d-big="${key}" title="Bigger view" aria-label="Bigger view of ${esc(label)}">⤢</button>`;
  const parent = (p, i) => `<figure>${d.parents?.[i] ? `<canvas width="264" height="320" data-f3dp="${i}" aria-label="${esc(p.first)}, from their saved face"></canvas>${big("p" + i, p.first)}`
      : faceHtml(p, "big", true)}<figcaption><b>${esc(p.first)}</b>${role(i) ? "<br>" + esc(role(i)) : ""}</figcaption></figure>`;
  const kid = d.sex === "f" ? "daughter" : "son";
  const missing = [A, B].map((p, i) => f3dMissingText(p, d.parents?.[i], true)).filter(Boolean).join(" ");   // (Phase 5, P16)
  // As a baby: in the game every newborn has the same plain baby head, so only its skin and eye colours differ (said in words below)
  const babyWords = c => `${(c.baby.skin[0] || "?").toLowerCase()} skin and ${(c.baby.eyes[0] || "?").toLowerCase()} eyes`;
  out.innerHTML = `<div class="f3d-tree">`
    + `<div class="f3d-par" role="group" aria-label="The parents">${parent(A, 0)}<div class="wed" aria-hidden="true"><span>♥</span></div><div class="wed-down" aria-hidden="true"></div>${parent(B, 1)}</div>`
    + `<div class="f3d-down" aria-hidden="true"></div>`
    + `<div class="f3d-kids" role="list" style="--n:${d.stages.length}">` + d.stages.map((s, i) =>
      `<figure role="listitem"><canvas width="264" height="320" data-f3d="${i}" aria-label="Their ${kid} as ${esc(aAge(s.age))}"></canvas>${big("k" + i, `their ${kid} as ${aAge(s.age)}`)}<figcaption>${esc(s.age)}</figcaption></figure>`).join("")
    + `</div>`
    + (d.twin ? `<p class="f3d-twinhead">And a possible twin (${d.twin.sex === "f" ? "a girl" : "a boy"}): ${esc(d.twin.hair.toLowerCase())} hair · ${esc(f3dEye(d.twin.eyes))} eyes · ${esc((d.twin.skin_name || "tone " + d.twin.skin).toLowerCase())} skin</p>`
      + `<div class="f3d-kids" role="list" style="--n:${d.twin.stages.length}">` + d.twin.stages.map((s, i) =>
        `<figure role="listitem"><canvas width="264" height="320" data-f3dt="${i}" aria-label="The twin as ${esc(aAge(s.age))}"></canvas>${big("t" + i, `the twin as ${aAge(s.age)}`)}<figcaption>${esc(s.age)}</figcaption></figure>`).join("") + `</div>` : "")
    + `</div>`;
  // (Part 7) what the child is like goes under the Child and View rows, so they sit right under the faces
  $("#f3dDesc").innerHTML = `<div class="f3d-desc"><div class="looks">${d.sex === "f" ? "Their daughter" : "Their son"}, at every age · ${esc(d.hair.toLowerCase())} hair · ${esc(f3dEye(d.eyes))} eyes · ${esc((d.skin_name || "tone " + d.skin).toLowerCase())} skin</div>`
    + (d.baby ? `<div class="hint">As a baby: ${esc(babyWords(d))}. Every newborn has the same face in the game, so babies only differ by their colours; the faces start at toddler.</div>` : "")
    + (d.carries?.hair || d.carries?.eyes ? `<div class="hint">Also carries ${[d.carries.hair ? `${esc(d.carries.hair.toLowerCase())} hair` : "", d.carries.eyes ? `${esc(d.carries.eyes.toLowerCase())} eyes` : ""].filter(Boolean).join(" and ")} (hidden, for their own children)</div>` : "")
    + reg
    + (d.dominant?.length ? `<div class="hint">Dominant face parts (favoured in their own children): ${esc(d.dominant.join(", "))}</div>` : "")
    + (d.custom && Object.keys(d.custom).length ? `<div class="hint">Custom ${esc(Object.keys(d.custom).join(" and "))} colour: drawn with the nearest game colour.</div>` : "")
    + (missing ? `<div class="hint f3d-miss">${esc(missing)} ${f3dMissingLink}</div>` : "")
    + `<small class="hint">${d.first_born ? "A copy of their first child's genes and face; boy or girl is still 50/50."
      : "The game's real baby will be one of these possibilities: it rolls them with its own dice at the birth. Another child shows another."}</small></div>`;
  const ref = f3dRef(d);
  for (const v of f3dViews) try { v.close(); } catch {}
  const views = f3dViews = [...out.querySelectorAll("canvas[data-f3d]")].map((c, i) => f3dView(c, d.stages[i], ref))
    .concat([...out.querySelectorAll("canvas[data-f3dp]")].map(c => f3dView(c, d.parents[+c.dataset.f3dp], ref)))
    .concat([...out.querySelectorAll("canvas[data-f3dt]")].map(c => f3dView(c, d.twin.stages[+c.dataset.f3dt], ref)));
  f3dExpress();
  $("#f3dSave").onclick = () => f3dSave(out, d, A, B);
  $("#f3dReal").onclick = () => { store.set("f3dReal", !store.get("f3dReal", false)); renderPanel(); };
  $("#f3dCas").onclick = () => { store.set("f3dCas", !store.get("f3dCas", false)); renderPanel(); };
  $("#dBody").querySelectorAll("[data-f3d-big]").forEach(b => b.onclick = () => f3dBig(d, A, B, b.dataset.f3dBig));
  f3dTurning(out, views, c => f3dBig(d, A, B, c.dataset.f3d !== undefined ? "k" + c.dataset.f3d : c.dataset.f3dt !== undefined ? "t" + c.dataset.f3dt : "p" + c.dataset.f3dp));
}
/* Backgrounds, furniture and hand shapes, kept for Studio's Scene (scene.js uses these lists). They were the photo
   studio's (7.73 to 7.83), which Scene replaced; it was retired in Part 7. */
const F3D_BACKDROPS = [["dark", "Dark grey", [[0, "#1f2328"], [1, "#1f2328"]]], ["light", "Light grey", [[0, "#eef0f2"], [1, "#c6cbd1"]]],
  ["white", "White", [[0, "#ffffff"], [1, "#ffffff"]]], ["sky", "Blue sky", [[0, "#5d9bd5"], [0.62, "#cfe6f6"], [0.62, "#9cbf72"], [1, "#6f9650"]]],
  ["garden", "Garden", [[0, "#9ccbe8"], [0.58, "#e2f1f9"], [0.58, "#7fb069"], [1, "#4f7f3f"]]],
  ["room", "Living room", [[0, "#efe4cf"], [0.6, "#dccbab"], [0.6, "#9b7653"], [1, "#6f5038"]]],
  ["sunset", "Sunset", [[0, "#2b2d5c"], [0.4, "#c4566f"], [0.62, "#f6b26b"], [0.62, "#6b4f3a"], [1, "#3e2e22"]]],
  ["night", "Night", [[0, "#070b1d"], [0.62, "#1d2b4f"], [0.62, "#22272e"], [1, "#121519"]]]];
/* The game's furniture (face3d.OBJECTS). */
const F3D_OBJECTS = [["sofa", "Sofa"], ["loveseat", "Loveseat"], ["armchair", "Armchair"], ["diningchair", "Dining chair"], ["diningtable", "Dining table"],
  ["coffeetable", "Coffee table"], ["doublebed", "Double bed"], ["singlebed", "Single bed"], ["plant", "Potted plant"], ["lamp", "Floor lamp"],
  ["bookcase", "Bookcase"], ["fireplace", "Fireplace"], ["stereo", "Stereo"], ["rug", "Rug"], ["hottub", "Hot tub"]];
const f3dBackdropCss = stops => `linear-gradient(${stops.map(([at, c]) => `${c} ${Math.round(at * 100)}%`).join(", ")})`;
/* Hand shapes (degrees): each finger's two joints curled about their own z axis (the right hand's way; the left's
   mirrored), the thumb's base swung about z and its joints curled about x (checked against the game's animations). */
const F3D_HANDS = [["", "As the pose has them"], ["open", "Open"], ["relaxed", "Relaxed"], ["fist", "Fist"], ["point", "Pointing"],
  ["thumbsup", "Thumbs up"], ["peace", "Peace sign"]];
const F3D_HAND_SHAPES = {open: {thumb: [0, 0, 0], index: [0, 0], mid: [0, 0], pinky: [0, 0]},
  relaxed: {thumb: [15, -5, -10], index: [12, 18], mid: [16, 22], pinky: [20, 26]},
  fist: {thumb: [40, -20, -60], index: [82, 95], mid: [86, 96], pinky: [88, 98]},
  point: {thumb: [40, -20, -60], index: [0, 0], mid: [86, 96], pinky: [88, 98]},
  thumbsup: {thumb: [0, 0, 0], index: [82, 95], mid: [86, 96], pinky: [88, 98]},
  peace: {thumb: [40, -20, -60], index: [0, 0], mid: [0, 0], pinky: [88, 98]}};
/* (Studio 1.04, plan 2b) Changing from one animation or pose to another as the game does: over 233 ms (half the clip
   if it's shorter than 467 ms), a straight-line weight, each bone's turn and place blended relative to its parent
   (spherically, or a plain blend when the two turns are nearly the same), so limbs keep their length on the way.
   bones: [bone number] = {q, t} in the room; a tree says each bone's nearest drawn parent (treeOf: face3d's "parents"
   with the frames; treeOfSk: a posed skeleton). The same sums as Studio's S3.fadePose. */
const F3D_FADE = (() => {
  const MS = 700 / 3;
  const qmul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
  const conj = q => [-q[0], -q[1], -q[2], q[3]];
  const qrot = (q, v) => {
    const [x, y, z, w] = q, tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]);
    return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)];
  };
  const slerp = (a, b, t) => {
    let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
    const s = d < 0 ? -1 : 1; d *= s;
    if (d > 0.9995) { const q = a.map((c, i) => c + (s * b[i] - c) * t), n = Math.hypot(...q) || 1; return q.map(c => c / n); }
    const th = Math.acos(d), k0 = Math.sin((1 - t) * th) / Math.sin(th), k1 = s * Math.sin(t * th) / Math.sin(th);
    return a.map((c, i) => k0 * c + k1 * b[i]);
  };
  const lerp = (a, b, t) => [0, 1, 2].map(c => a[c] + (b[c] - a[c]) * t);
  const local = (P, X) => { const c = conj(P.q); return {q: qmul(c, X.q), t: qrot(c, [X.t[0] - P.t[0], X.t[1] - P.t[1], X.t[2] - P.t[2]])}; };
  const fadeMs = clipMs => Math.max(1, Math.min(MS, (clipMs || 0) / 2 || MS));
  const treeOf = anim => {
    if (!anim?.parents || anim.parents.length !== anim.bones?.length) return null;
    const parent = {}, order = [], seen = new Set(), add = k => {
      if (seen.has(k)) return;
      seen.add(k);
      if (anim.parents[k] >= 0) add(anim.parents[k]);
      order.push(anim.bones[k]);
    };
    anim.bones.forEach((b, k) => { parent[b] = anim.parents[k] >= 0 ? anim.bones[anim.parents[k]] : -1; });
    anim.bones.forEach((b, k) => add(k));
    return {order, parent};
  };
  const treeOfSk = sk => {
    if (!sk?.num) return null;
    const parent = {}, order = [];
    sk.num.forEach((n, i) => {
      if (n < 0) return;
      let p = sk.parent[i];
      while (p >= 0 && sk.num[p] < 0) p = sk.parent[p];
      parent[n] = p >= 0 ? sk.num[p] : -1; order.push(n);
    });
    return {order, parent};
  };
  const blend = (from, to, w, tree) => {
    if (!from || !to || w >= 1) return to;
    w = Math.max(0, w);
    const out = [], order = tree?.order || to.map((x, b) => b).filter(b => to[b]);
    for (const b of order) {
      const f = from[b], g = to[b];
      if (!g) continue;
      if (!f) { out[b] = g; continue; }
      const p = tree ? tree.parent[b] : -1;
      if (p === undefined || p < 0 || !from[p] || !to[p] || !out[p]) { out[b] = {q: slerp(f.q, g.q, w), t: lerp(f.t, g.t, w)}; continue; }
      const lf = local(from[p], f), lg = local(to[p], g), q = slerp(lf.q, lg.q, w), t = lerp(lf.t, lg.t, w), P = out[p];
      const r = qrot(P.q, t);
      out[b] = {q: qmul(P.q, q), t: [r[0] + P.t[0], r[1] + P.t[1], r[2] + P.t[2]]};
    }
    to.forEach((g, b) => { if (g && !out[b]) out[b] = g; });
    return out;
  };
  return {MS, fadeMs, treeOf, treeOfSk, blend};
})();
/* All the faces on one picture, with names and ages, saved to the Downloads folder. */
function f3dSave(out, d, A, B) {
  const kids = [...out.querySelectorAll("canvas[data-f3d]")], pars = [...out.querySelectorAll("canvas[data-f3dp]")], twins = [...out.querySelectorAll("canvas[data-f3dt]")];
  const w = 396, h = 480, pad = 16, cols = Math.max(kids.length, twins.length, 1), rows = (pars.length ? 1 : 0) + 1 + (twins.length ? 1 : 0);   // 1.5 times the old size
  // (8.35) the twin too, and a title in words (the roll's number meant nothing to a player)
  const title = `${A.first} and ${B.first}: a possible ${d.sex === "f" ? "daughter" : "son"}${twins.length && d.twin ? ` and ${d.sex === "f" ? "her" : "his"} twin ${d.twin.sex === "f" ? "sister" : "brother"}` : ""}`;
  const cv = document.createElement("canvas");
  cv.width = pad + cols * (w + pad); cv.height = 70 + rows * (h + 40);
  const parentX = i => cv.width / 2 + (i ? pad / 2 + 24 : -pad / 2 - 24 - w);   // the two parents side by side, centred
  const c = cv.getContext("2d");
  c.fillStyle = "#ffffff"; c.fillRect(0, 0, cv.width, cv.height);
  c.fillStyle = "#1c2620"; c.font = "700 22px Segoe UI, system-ui, sans-serif";
  c.fillText(title, pad, 36);
  c.font = "14px Segoe UI, system-ui, sans-serif"; c.fillStyle = "#56645b";
  c.fillText(`${d.hair.toLowerCase()} hair · ${f3dEye(d.eyes)} eyes · ${(d.skin_name || "tone " + d.skin).toLowerCase()} skin · made with Sims 2 Tracker`, pad, 58);
  const put = (canvas, i, row, label, px) => {
    const x = px ?? pad + i * (w + pad), y = 70 + row * (h + 40);
    c.drawImage(canvas, x, y, w, h);
    c.fillStyle = "#1c2620"; c.font = "600 15px Segoe UI, system-ui, sans-serif"; c.fillText(label, x + 4, y + h + 22);
  };
  pars.forEach(p => put(p, 0, 0, [A, B][+p.dataset.f3dp].first, parentX(+p.dataset.f3dp)));
  kids.forEach((k, i) => put(k, i, pars.length ? 1 : 0, d.stages[i].age));
  twins.forEach(k => put(k, +k.dataset.f3dt, rows - 1, `Twin: ${d.twin.stages[+k.dataset.f3dt].age}`));
  cv.toBlob(blob => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${title.replace(": ", ", ")}.png`.replace(/[^\p{L}\p{N} ,.'-]/gu, "");
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    toast("Saved to Windows' Downloads folder");
  });
}
/* A Sim's page: "Expecting twins" (from the pregnancy the game keeps in their inventory). */
function expectingTag(s) {
  if (!s?.expecting || s.dead) return "";
  const dad = s.expecting_by && simsByGuid().get(s.expecting_by);
  return ` <span class="tag" title="${dad && fullName(dad).trim() ? `By ${esc(fullName(dad))}. ` : ""}Read from your last save">Expecting ${esc(s.expecting)}</span>`;
}
/* "a toddler", "an adult", "an elder" */
function aAge(age) { const w = String(age).toLowerCase(); return (/^[aeiou]/.test(w) ? "an " : "a ") + w; }
function f3dEye(t) { return {dkbrown: "dark brown", dkblue: "dark blue", ltblue: "light blue", gray: "grey", green: "green", alien: "alien"}[t] || t; }
/* How the game lights, frames and shades a Sim in its saved portraits, from its own files (the shader scripts in
   Materials.package, the light rigs in LightRigs.package; see face3d.py), checked against 74 Sims' portraits:
   - the "UIPieMenu" light rig with its tuning file: directional lights, sent with the faces (d.portrait.lights:
     [direction towards the light, colour x strength]; the head faces +y, up is +z, the camera's right is -x);
   - its camera: d.portrait.dist (3.387 m) in front, an 8.5-degree view (the portrait's width here; the picture
     is taller, so it shows a little more above and below), looking level at the middle of the face (plus "lift");
   - portraits draw every Sim material (face, hair, clothes) the "fixed function" way: lit at each point of
     the mesh (then blended across each triangle), the material taking 0.4 of the light (simMaterialLightingScale
     0.8, halved), capped at full light, then the texture times twice that ("multiplyScale2"), capped at white;
     a plain "StandardMaterial" (a full beard, the twain and handlebar moustaches, a few hats' parts) isn't
     dimmed by the 0.8, so takes 0.5 (a piece's "light"), and is drawn on its side facing the camera only
     ("oneside": its stdMatCullMode, cullClockwise unless it says none);
   - no shine: "no sim material can have specular" (SimMaterialSetup sets its power to 0); the plain beards'
     faint one isn't drawn either (the portraits match better without it);
   - a material that blends ("blend") is laid over what's behind by its texture's transparency and doesn't hide
     what comes after; one with an alpha test leaves out its pixels below the test (cut), the rest solid. */
// frame: the point looked at (x, height), the lens (1 / tan of half the view, times any zoom), the picture's
// width / height; dist: the camera's distance; L, K: the lights (unused ones black); gain: the share of the light
// the material takes (0.4 for Sim materials, 0.5 for plain ones)
const F3D_VS = `attribute vec3 p; attribute vec2 t; attribute vec3 n; uniform vec4 frame; uniform vec4 rot; uniform float dist;
uniform vec3 L[8]; uniform vec3 K[8]; uniform float gain;
varying vec2 vt; varying vec3 vc;
vec3 turn(vec3 q) {   // yaw about the up axis, then tilt about the sideways axis
  float x = q.x * rot.x - q.y * rot.y, y = q.x * rot.y + q.y * rot.x;
  return vec3(x, y * rot.z - q.z * rot.w, y * rot.w + q.z * rot.z);
}
void main() {
  vec3 q = turn(p - vec3(frame.x, 0.0, frame.y)), m = turn(n), dif = vec3(0.0);
  for (int i = 0; i < 8; i++) dif += K[i] * max(dot(m, L[i]), 0.0);
  vc = min(gain * dif, vec3(1.0)); vt = t;
  float depth = dist - q.y;   // the camera looks along -y from (frame.x, dist, frame.y)
  // (depth: up to 8 m either side of the middle of the view is kept)
  gl_Position = vec4(-q.x * frame.z, q.z * frame.z * frame.w, (depth - dist) * depth * 0.125, depth);
}`;
/* The game's portrait lights and camera (UIPieMenu, as face3d.py reads it), for when the tracker didn't send them. */
const F3D_GAME_LOOK = {dist: 3.3868, fov: 8.5, lift: 0.005, lights: [
  [[0.4349, 0.7945, 0.4237], [1.6452, 1.6452, 1.4076]], [[0, 0, -1], [0.864, 0.864, 0.96]], [[-0.9816, 0, 0.1908], [0.84, 0.798, 0.714]],
  [[-0.3803, -0.9168, -0.1222], [0.2976, 0.3963, 0.6]], [[0.2934, -0.829, 0.4761], [0.6912, 0.6668, 0.5633]]]};
let F3D_LOOK = F3D_GAME_LOOK;
/* (7.82) "Create-a-Sim view": the face as Create-a-Sim's own camera and lights show it, from the game's podium
   (CASPodiumArea and CAS_lighting.txt; the anthropometry session's cas_camera_lighting.json). The camera is level,
   0.67 m from an adult (teen 0.68, child 0.56; the others use the adult's), 6.8 degrees to the Sim's left, a little
   below the middle of the face; its lens is 54 degrees wide on a 16:9 screen, so 32 degrees tall, which is what is
   kept here. Lights: key from the left-front 38 degrees up, fill from the right-front, bounce from below, the
   mirror's bounce from behind on the right, and the skylight from above. Faces only: whole bodies keep their own. */
const F3D_CAS_LIGHTS = [[[-0.6998, 0.3714, 0.6101], [1.5, 1.3875, 1.305]], [[0.3173, 0.7302, 0.6051], [0.825, 0.7631, 0.7178]],
  [[-0.1733, 0.7895, -0.5888], [0.7, 0.651, 0.525]], [[0.5972, -0.7913, -0.1311], [0.8, 0.8, 0.8]], [[0, 0, 1], [0.261, 0.2775, 0.3]]];
const F3D_CAS_CAMERA = {T: [0.677, -0.107], C: [0.555, -0.144], A: [0.669, -0.078]};   // [metres away, height above the face's middle in face heights]
function f3dCasLook(stage) {
  const g = F3D_CAS_CAMERA[{Teen: "T", Child: "C"}[stage?.age]] || F3D_CAS_CAMERA.A;   // (parents' faces say "Parent": the adult's)
  return {dist: g[0], up: g[1], lights: F3D_CAS_LIGHTS, cas: true, yaw: -6.8 * Math.PI / 180};
}
const F3D_ADULT_FACE = 0.239;   // an adult's face, chin to crown (m): each face is shown at this size unless Real sizes is on
// cut: the material's alpha test (0 to 1, 0 = none); blend: 1 for a blended material (its transparency kept)
const F3D_FS = `precision mediump float; uniform sampler2D tex; uniform float cut; uniform float blend; varying vec2 vt; varying vec3 vc;
void main() {
  vec4 c = texture2D(tex, vt);
  if (cut > 0.0 && c.a < cut) discard;
  gl_FragColor = vec4(min(2.0 * c.rgb * vc, vec3(1.0)), blend > 0.5 ? c.a : 1.0);
}`;
/* A game texture ({w, h, rgba}): fetched once as the game stores it (DXT1/3/5 blocks or plain RGBA, see
   Planner._png in face3d.py), decoded here (in the browser, off the tracker's own process) and shared by every
   face that uses it. Null if it can't be had. */
const F3D_TEX = new Map(), F3D_TEX_SIZE = new Map(), F3D_TEX_MB = 384;
function f3dTex(id) {
  if (!F3D_TEX.has(id)) {
    // (7.79) oldest first, keeping up to F3D_TEX_MB of decoded textures (a 1024-pixel outfit is 4 MB, most are far
    // smaller): a household of eight's outfits, faces and hair all stay, where 40 textures didn't
    let mb = 0;
    for (const v of F3D_TEX_SIZE.values()) mb += v;
    while (F3D_TEX.size > 24 && mb > F3D_TEX_MB) {
      const old = F3D_TEX.keys().next().value;
      mb -= F3D_TEX_SIZE.get(old) || 0;
      F3D_TEX.delete(old); F3D_TEX_SIZE.delete(old);
    }
    const got = fetch(`/api/face3d/tex/${encodeURIComponent(id)}.bin`).then(r => r.ok ? r.arrayBuffer() : null).then(buf => {
      if (!buf || buf.byteLength < 16) return null;
      const v = new DataView(buf);
      if (v.getUint32(0, true) !== 0x58543253) return null;   // "S2TX"
      const w = v.getUint32(4, true), h = v.getUint32(8, true), fmt = v.getUint32(12, true);
      const data = new Uint8Array(buf, 16), rgba = fmt ? f3dDxt(data, w, h, fmt) : new Uint8ClampedArray(buf, 16, w * h * 4);
      // kept as the game's own bytes: a 2D canvas would store them premultiplied, turning the colour of every
      // see-through texel black (the game's hair keeps its colour there), which showed as dark hair edges
      if (F3D_TEX.get(id) === got) F3D_TEX_SIZE.set(id, w * h * 4 / 2 ** 20);   // (not one dropped while it was fetched)
      return {w, h, rgba: new Uint8Array(rgba.buffer, rgba.byteOffset, w * h * 4)};
    }).catch(() => null);
    F3D_TEX.set(id, got);
    got.then(cv => { if (!cv && F3D_TEX.get(id) === got) F3D_TEX.delete(id); });   // a failure isn't kept: tried again next time
  }
  return F3D_TEX.get(id);
}
/* A face's texture layers (skin, then eyes, brows...) painted one over another, each stretched to the first's
   size (bilinear) and laid on by its own transparency. The skin's own colour stays where it is see-through
   (the face is drawn solid, its transparency unused), never black. */
function f3dLayers(imgs) {
  const base = imgs[0], w = base.w, h = base.h, out = new Uint8Array(base.rgba);
  for (const img of imgs.slice(1)) {
    if (!img) continue;
    const {w: lw, h: lh, rgba: L} = img, sx = lw / w, sy = lh / h;
    for (let y = 0; y < h; y++) {
      const fy = Math.max(0, Math.min(lh - 1, (y + 0.5) * sy - 0.5)), y0 = Math.floor(fy), y1 = Math.min(lh - 1, y0 + 1), ty = fy - y0;
      for (let x = 0; x < w; x++) {
        const fx = Math.max(0, Math.min(lw - 1, (x + 0.5) * sx - 0.5)), x0 = Math.floor(fx), x1 = Math.min(lw - 1, x0 + 1), tx = fx - x0;
        const a = 4 * (y0 * lw + x0), b = 4 * (y0 * lw + x1), c = 4 * (y1 * lw + x0), d = 4 * (y1 * lw + x1);
        const wa = (1 - tx) * (1 - ty), wb = tx * (1 - ty), wc = (1 - tx) * ty, wd = tx * ty;
        // weighted by transparency, so a see-through texel's colour doesn't bleed into its neighbours
        const al = (L[a + 3] * wa + L[b + 3] * wb + L[c + 3] * wc + L[d + 3] * wd) / 255;
        if (al <= 0) continue;
        const o = 4 * (y * w + x);
        for (let k = 0; k < 3; k++) {
          const col = (L[a + k] * L[a + 3] * wa + L[b + k] * L[b + 3] * wb + L[c + k] * L[c + 3] * wc + L[d + k] * L[d + 3] * wd) / (255 * al);
          out[o + k] = Math.round(col * al + out[o + k] * (1 - al));
        }
        out[o + 3] = Math.round(255 * al + out[o + 3] * (1 - al));
      }
    }
  }
  return {w, h, rgba: out};
}
/* A pet's coat (7.75, face3d.coat_layers): the first colour all over, then each colour laid over it where its mask
   is light, by its amount (0-255), every picture stretched to the biggest one's size; alpha (a fur card's or a
   tail brush's mask) makes the piece see-through where it's dark. layers: [[img, mask img or null, amount]]. */
function f3dCoat(layers, alpha) {
  const all = [...layers.flatMap(([t, m]) => [t, m]), alpha].filter(Boolean);
  const w = Math.max(...all.map(m => m.w)), h = Math.max(...all.map(m => m.h)), out = new Uint8Array(w * h * 4);
  const at = (img, x, y, c) => {   // bilinear, the picture stretched to w by h
    const fx = Math.max(0, Math.min(img.w - 1, (x + 0.5) * img.w / w - 0.5)), fy = Math.max(0, Math.min(img.h - 1, (y + 0.5) * img.h / h - 0.5));
    const x0 = Math.floor(fx), y0 = Math.floor(fy), x1 = Math.min(img.w - 1, x0 + 1), y1 = Math.min(img.h - 1, y0 + 1), tx = fx - x0, ty = fy - y0, R = img.rgba;
    return (R[4 * (y0 * img.w + x0) + c] * (1 - tx) + R[4 * (y0 * img.w + x1) + c] * tx) * (1 - ty)
         + (R[4 * (y1 * img.w + x0) + c] * (1 - tx) + R[4 * (y1 * img.w + x1) + c] * tx) * ty;
  };
  const [base] = layers[0];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const o = 4 * (y * w + x);
    let r = at(base, x, y, 0), g = at(base, x, y, 1), b = at(base, x, y, 2);
    for (let k = 1; k < layers.length; k++) {
      const [img, mask, amt] = layers[k];
      if (!img) continue;
      const m = (mask ? at(mask, x, y, F3D_MASK_CH) / 255 : 1) * amt / 255;
      if (m <= 0) continue;
      r += (at(img, x, y, 0) - r) * m; g += (at(img, x, y, 1) - g) * m; b += (at(img, x, y, 2) - b) * m;
    }
    out[o] = r; out[o + 1] = g; out[o + 2] = b; out[o + 3] = alpha ? at(alpha, x, y, F3D_ALPHA_CH) : 255;
  }
  return {w, h, rgba: out};
}
const F3D_MASK_CH = 0, F3D_ALPHA_CH = 3;   // which channel of a coat's mask, and of a see-through piece's mask, the game reads
/* DXT1 (4), DXT3 (5) and DXT5 (8) blocks to RGBA: the same as face3d.dxt_decode. */
function f3dDxt(d, w, h, fmt) {
  const out = new Uint8ClampedArray(w * h * 4), bs = fmt === 4 ? 8 : 16;
  const c565 = c => [((c >> 11) & 31) * 255 / 31 | 0, ((c >> 5) & 63) * 255 / 63 | 0, (c & 31) * 255 / 31 | 0];
  let o = 0;
  for (let by = 0; by < h; by += 4) for (let bx = 0; bx < w; bx += 4) {
    const co = fmt === 4 ? o : o + 8;
    const c0 = d[co] | d[co + 1] << 8, c1 = d[co + 2] | d[co + 3] << 8;
    const bits = (d[co + 4] | d[co + 5] << 8 | d[co + 6] << 16 | d[co + 7] << 24) >>> 0;
    const a = c565(c0), b = c565(c1);
    let pal, tr = -1;
    if (c0 > c1 || fmt !== 4) pal = [a, b, a.map((x, i) => (2 * x + b[i]) / 3 | 0), a.map((x, i) => (x + 2 * b[i]) / 3 | 0)];
    else { pal = [a, b, a.map((x, i) => (x + b[i]) / 2 | 0), [0, 0, 0]]; tr = 3; }
    const alpha = new Array(16);
    if (fmt === 5) for (let k = 0; k < 16; k++) alpha[k] = ((d[o + (k >> 1)] >> (4 * (k & 1))) & 15) * 17;
    else if (fmt === 8) {
      const a0 = d[o], a1 = d[o + 1], ap = [a0, a1];
      if (a0 > a1) for (let k = 0; k < 6; k++) ap.push(((6 - k) * a0 + (k + 1) * a1) / 7 | 0);
      else { for (let k = 0; k < 4; k++) ap.push(((4 - k) * a0 + (k + 1) * a1) / 5 | 0); ap.push(0, 255); }
      let lo = d[o + 2] | d[o + 3] << 8 | d[o + 4] << 16, hi = d[o + 5] | d[o + 6] << 8 | d[o + 7] << 16;
      for (let k = 0; k < 16; k++) alpha[k] = ap[k < 8 ? (lo >> (3 * k)) & 7 : (hi >> (3 * (k - 8))) & 7];
    } else for (let k = 0; k < 16; k++) alpha[k] = ((bits >>> (2 * k)) & 3) === tr ? 0 : 255;
    for (let k = 0; k < 16; k++) {
      const x = bx + (k & 3), y = by + (k >> 2);
      if (x < w && y < h) {
        const c = pal[(bits >>> (2 * k)) & 3], q = 4 * (y * w + x);
        out[q] = c[0]; out[q + 1] = c[1]; out[q + 2] = c[2]; out[q + 3] = alpha[k];
      }
    }
    o += bs;
  }
  return out;
}
/* A face's width and height in the game's units (metres): a toddler's face is about 0.13 x 0.16, an adult's
   0.17 x 0.24 (the game's own head meshes). */
function f3dSize(stage) {
  const pos = new Float32Array(Uint8Array.from(atob(stage.face.pos), c => c.charCodeAt(0)).buffer);
  let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
  for (let i = 0; i < pos.length; i += 3) { x0 = Math.min(x0, pos[i]); x1 = Math.max(x1, pos[i]); z0 = Math.min(z0, pos[i + 2]); z1 = Math.max(z1, pos[i + 2]); }
  return [x1 - x0, z1 - z0];
}
/* With "Real sizes" on: the biggest face of the family, which every face is then drawn to scale with. */
function f3dRef(d) {
  if (!store.get("f3dReal", false)) return null;
  const all = [...d.stages, ...(d.parents || []).filter(Boolean)].map(f3dSize);
  return [Math.max(...all.map(x => x[0])), Math.max(...all.map(x => x[1]))];
}
/* A face (and its hair) drawn with WebGL on a canvas. draw(yaw, tilt, zoom) turns it; the face texture
   is the game's layers (skin, eyes, stubble, make-up, brows) painted together here at full size.
   With opts.whole (the bigger view's Whole body, the stage's outfit sent head to toe) the whole Sim is framed
   instead of the face, and draw's fourth value moves the view up (+) or down (-) the body, in metres;
   view.range is [lowest, highest] of the Sim, so the bigger view knows how far it can go. */
/* (7.81) A 3D picture the browser took away and didn't give back is made again (view.onDead), but no more than
   a few times a minute, so a browser that keeps refusing 3D doesn't go round and round. */
const F3D_DEAD_WAIT = 1500;
let f3dRevivals = [];
function f3dRevive() {
  const now = Date.now();
  f3dRevivals = f3dRevivals.filter(t => now - t < 60000);
  if (f3dRevivals.length >= 4) return false;
  f3dRevivals.push(now);
  return true;
}
/* (Phase 3.4) Add to my video from the bigger view: what to add (the moving view for a few seconds, or a still
   picture) and which video, then Studio's video maker draws it at the end of that video. */
const f3dJs = new Map();
const f3dScript = src => f3dJs.get(src) || f3dJs.set(src, new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => { f3dJs.delete(src); no(new Error("its files didn't load")); }})))).get(src);
async function f3dToVideo(cv, title, moving) {
  if (!window.Studio) return;
  let videos = [];
  try { videos = (await api("/api/studio/edit/list")).videos || []; } catch {}
  let what = moving ? "10" : "still", vid = videos[0]?.id || "";
  const html = `<label class="ask-field"><span>What to add</span><select id="f3dVWhat">`
      + (moving ? [5, 10, 15, 20, 30].map(n => `<option value="${n}"${n === 10 ? " selected" : ""}>This view as it moves, ${n} seconds</option>`).join("") : "")
      + `<option value="still"${moving ? "" : " selected"}>This picture, held for 4 seconds</option></select></label>`
    + `<label class="ask-field"><span>Add it to</span><select id="f3dVVid">${videos.map(v => `<option value="${esc(v.id)}">${esc(v.name)}</option>`).join("")}<option value="">A new video</option></select></label>`
    + `<p class="hint">It goes at the end of the video, as a 1920×1080 clip. Open the video afterwards to move or trim it.</p>`;
  const pick = e => { if (e.target.id === "f3dVWhat") what = e.target.value; if (e.target.id === "f3dVVid") vid = e.target.value; };
  document.addEventListener("change", pick);
  const yes = await ask({title: "Add to my video", html, ok: "Add it"});
  document.removeEventListener("change", pick);
  if (!yes) return;
  const btn = $("#f3dBigVideo");
  if (btn) btn.disabled = true;
  try {
    await f3dScript("/studio/mp4write.js"); await f3dScript("/studio/videomake.js");
    toast(what === "still" ? "Adding the picture to your video…" : "Drawing the clip: keep this view open", false, 4000);
    const got = await window.StudioVideoMake.addFromCanvas({canvas: cv, secs: what === "still" ? 0 : +what, id: vid, name: String(title || "3D view").slice(0, 80)});
    if (got) toast(`Added to ${got.name}`, false, 8000, {action: {label: "Open the video", run: () => Studio.open("videos", {videos: got.id})}});
  } catch (e) { toast(couldnt("add it to your video", e), true); }
  finally { if (btn?.isConnected) btn.disabled = false; }
}
function f3dView(canvas, stage, ref = null, onReady = null, opts = {}) {
  // Drawn at the size it shows on screen (times the display's scaling, at least 264 px wide), not stretched.
  const dpr = Math.min(3, window.devicePixelRatio || 1);
  canvas.width = opts.size ? opts.size[0] : Math.max(264, Math.round((canvas.clientWidth || 264) * dpr));
  canvas.height = opts.size ? opts.size[1] : Math.round(canvas.width * 320 / 264);   // (opts.size: an off-screen picture's own)
  // Opaque (alpha: false), so hair edges softened by alpha-to-coverage never show the page through;
  // preserveDrawingBuffer so "Save as a picture" can copy it.
  const gl = canvas.getContext("webgl", {antialias: true, alpha: false, preserveDrawingBuffer: true});
  if (!gl) { canvas.replaceWith(Object.assign(document.createElement("p"), {className: "hint", textContent: "Couldn't draw in 3D: this window can't use the PC's graphics. Turn on graphics acceleration in Edge's settings, or update the graphics driver, then open the tracker again."})); return null; }
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  // (7.80) the programs, made again if the graphics card is reset (see webglcontextrestored below)
  let prog, loc;
  const setup = () => {
    prog = gl.createProgram();
    gl.attachShader(prog, sh(gl.VERTEX_SHADER, F3D_VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, F3D_FS)); gl.linkProgram(prog);
    gl.useProgram(prog);
    loc = {p: gl.getAttribLocation(prog, "p"), t: gl.getAttribLocation(prog, "t"), n: gl.getAttribLocation(prog, "n"),
           frame: gl.getUniformLocation(prog, "frame"), rot: gl.getUniformLocation(prog, "rot"), cut: gl.getUniformLocation(prog, "cut"),
           blend: gl.getUniformLocation(prog, "blend"), dist: gl.getUniformLocation(prog, "dist"),
           L: gl.getUniformLocation(prog, "L"), K: gl.getUniformLocation(prog, "K"), gain: gl.getUniformLocation(prog, "gain")};
  };
  setup();
  const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;
  // a part's points, texture places, shading and triangles on the graphics card, as they are now (posed, with its
  // expression: pt.out and pt.src), so a reset graphics card gets them back as they were
  const toCard = pt => {
    const buf = data => { const bb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bb); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); return bb; };
    pt.p = buf(pt.out || pt.src || pt.pos); pt.t = buf(pt.uv); pt.n = buf(pt.nout || pt.nor);
    pt.i = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pt.i); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, pt.tri, gl.STATIC_DRAW);
    return pt;
  };
  const build = m => {
    // big custom content meshes come with 32-bit indices: drawn with them where the graphics card can, else left out
    if (m.tri32 && !gl.getExtension("OES_element_index_uint")) return null;
    const pos = new Float32Array(bytes(m.pos)), uv = new Float32Array(bytes(m.uv)), tri = m.tri32 ? new Uint32Array(bytes(m.tri)) : new Uint16Array(bytes(m.tri));
    // Hair comes with the game's own shading directions; a face is reshaped, so its are worked out here.
    const nor = m.nor ? new Float32Array(bytes(m.nor)) : new Float32Array(pos.length);
    for (let i = 0; i < tri.length && !m.nor; i += 3) {
      const [a, b, c] = [tri[i] * 3, tri[i + 1] * 3, tri[i + 2] * 3];
      const e1 = [pos[b] - pos[a], pos[b + 1] - pos[a + 1], pos[b + 2] - pos[a + 2]], e2 = [pos[c] - pos[a], pos[c + 1] - pos[a + 1], pos[c + 2] - pos[a + 2]];
      const nx = e1[1] * e2[2] - e1[2] * e2[1], ny = e1[2] * e2[0] - e1[0] * e2[2], nz = e1[0] * e2[1] - e1[1] * e2[0];
      for (const k of [a, b, c]) { nor[k] += nx; nor[k + 1] += ny; nor[k + 2] += nz; }
    }
    // The game's meshes repeat a corner where its texture is cut (seams); share the shading across those
    // copies, as the game's own normals do, so no crease shows down the face.
    const same = new Map();
    for (let k = 0; k < pos.length; k += 3) {
      const key = `${Math.round(pos[k] * 2e4)},${Math.round(pos[k + 1] * 2e4)},${Math.round(pos[k + 2] * 2e4)}`;
      const g = same.get(key); if (g) g.push(k); else same.set(key, [k]);
    }
    for (const g of m.nor ? [] : same.values()) {
      if (g.length < 2) continue;
      const sum = [0, 0, 0];
      for (const k of g) { sum[0] += nor[k]; sum[1] += nor[k + 1]; sum[2] += nor[k + 2]; }
      for (const k of g) { nor[k] = sum[0]; nor[k + 1] = sum[1]; nor[k + 2] = sum[2]; }
    }
    // an animation's mesh comes at rest with its bone data (its "rig", face3d.skin_json): 4 bones and weights a point, the bind pose
    const skin = m.rig ? {idx: new Uint8Array(bytes(m.rig.idx)), w: new Float32Array(bytes(m.rig.w)), joints: new Float32Array(bytes(m.rig.joints))} : null;
    return toCard({pos, uv, nor, tri, count: tri.length, tex: null, solid: m.solid, tested: m.tested, layers: m.layers, morph: m.morph,
                   light: m.light || 0.4, oneside: !!m.oneside, skinBase: !!m.skin, type: m.tri32 ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT, size: m.tri32 ? 4 : 2, skin});
  };
  // drawn in this order: the outfit (neck and shoulders), the face over the top of its neck, then the hair
  const face = Object.assign(build(stage.face), {kind: "face"});
  const parts = [];
  const add = (m, kind, texIds) => { const b = m && build(m); if (b) parts.push(Object.assign(b, {kind, texIds})); };   // one that can't be drawn is left out
  for (const bp of stage.body?.parts || (stage.body ? [stage.body] : [])) add(bp.mesh, "body", bp.tex);   // an outfit: one piece per material
  parts.push(face);
  // a hairstyle's parts with a texture of their own (a hat: the game gives it its own material) go first, solid
  // (2402: but for see-through strands that lie over the hair's own, which go after it)
  for (const hp of stage.hair?.more || []) if (!hp.after) add(hp.mesh, "hair", hp.tex);
  add(stage.hair?.mesh, "hair", stage.hair?.tex);
  for (const hp of stage.hair?.more || []) if (hp.after) add(hp.mesh, "hair", hp.tex);
  // (8.38) skin, clothes and hair base from their outside only, as the game draws them (none of its Sim materials asks
  // for both sides): their insides showed through the gaps in long hair from behind
  if (!stage.pet) for (const pt of parts) pt.outside = pt.kind !== "hair" || pt.skinBase;
  // Framed as the game frames its saved portraits: its camera, looking level at the middle of the face. With Real
  // sizes (ref) every age is drawn as the game draws it (a toddler's head smaller); otherwise each face is brought
  // up to an adult's size, so a toddler's fills the picture as an adult's does.
  const fp = face.pos; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
  for (let i = 0; i < fp.length; i += 3) { x0 = Math.min(x0, fp[i]); x1 = Math.max(x1, fp[i]); z0 = Math.min(z0, fp[i + 2]); z1 = Math.max(z1, fp[i + 2]); }
  const look = store.get("f3dCas", false) && $("#f3dCas") && !opts.whole && !stage.pet ? f3dCasLook(stage) : F3D_LOOK;   // (only in a panel with its button, so it can be turned off where it shows)
  let s = (ref ? 1 : F3D_ADULT_FACE / Math.max(0.05, z1 - z0)) / (look.cas ? Math.tan(16 * Math.PI / 180) * canvas.width / canvas.height : Math.tan((look.fov || 8.5) * Math.PI / 360));
  let cz = (z0 + z1) / 2 + (look.cas ? look.up * (z1 - z0) : look.lift || 0);
  let range = [z0, z1];
  if (opts.whole) {   // the whole Sim, head to toe, filling 90% of the picture's height, centred on its middle
    let lo = 1e9, hi = -1e9;
    for (const pt of parts) for (let i = 2; i < pt.pos.length; i += 3) { lo = Math.min(lo, pt.pos[i]); hi = Math.max(hi, pt.pos[i]); }
    range = [lo, hi];
    // (an animation: 70% of the height, room for raised arms and jumps)
    // (a pet is longer than it is tall: it fits sideways too, at any turn)
    let len = 0;
    if (stage.pet) for (const pt of parts) for (let i = 0; i < pt.pos.length; i += 3) len = Math.max(len, 2 * Math.hypot(pt.pos[i], pt.pos[i + 1]));
    s = (opts.roomy ? 1.4 : 1.8) * (look.dist || 3.3868) / (Math.max(0.2, hi - lo, len * canvas.height / canvas.width) * canvas.width / canvas.height);
    cz = (lo + hi) / 2;
  }
  const cx = (x0 + x1) / 2;
  const lightL = new Float32Array(24), lightK = new Float32Array(24);
  (look.lights || []).slice(0, 8).forEach(([l, k], i) => {
    const len = Math.hypot(...l) || 1;
    for (let c = 0; c < 3; c++) { lightL[3 * i + c] = l[c] / len; lightK[3 * i + c] = k[c]; }
  });
  const upload = (part, src) => {
    part.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, part.tex);
    // the game's bytes as they are (colour not multiplied by transparency), so filtering and the smaller copies
    // below mix the game's own colours at strand edges, not black
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, src.w, src.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, src.rgba);
    // hair textures tile; a face or outfit fills its texture once, so its edges mustn't pick up the opposite edge
    const wrap = part.kind === "hair" ? gl.REPEAT : gl.CLAMP_TO_EDGE;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    // Smaller copies of the texture for when it's drawn small (game textures are powers of two), so skin
    // and hair don't shimmer; and sharper at an angle where the graphics card can.
    const pot = n => n > 0 && (n & (n - 1)) === 0;
    if (pot(src.w) && pot(src.h)) {
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      const an = gl.getExtension("EXT_texture_filter_anisotropic");
      if (an) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, gl.getParameter(an.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
    } else {
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    }
    view.draw(view.yaw, view.tilt, view.zoom, view.lift);
  };
  const loads = [];   // (each part's textures: view.loaded, for a picture taken once they're all on)
  const texFor = (part, ids, again = false) => {   // (again: after a graphics card reset, onReady isn't called twice)
    if (ids?.coat) {   // a pet's coat, painted here from the game's colours and masks (f3dCoat)
      const flat = [...ids.coat.flatMap(([t, m]) => [t, m]), ids.alpha];
      loads.push(Promise.all(flat.map(id => id ? f3dTex(id) : null)).then(imgs => {
        if (!imgs[0] || gl.isContextLost()) return;
        const layers = ids.coat.map((l, k) => [imgs[2 * k], imgs[2 * k + 1], l[2]]).filter(([t], k) => t || !k);
        upload(part, f3dCoat(layers, ids.alpha ? imgs[flat.length - 1] : null));
      }).then(() => { if (part === face && !again) onReady?.(); }));
      return;
    }
    const list = (Array.isArray(ids) ? ids : [ids]).filter(Boolean);
    if (!list.length) { if (part === face && !again) onReady?.(); return; }   // (7.80) nothing to wait for: ready now
    loads.push(Promise.all(list.map(f3dTex)).then(imgs => {
      if (part.kind === "hair") imgs = imgs.filter(Boolean);   // no scalp to be had: the hair's texture alone
      if (!imgs[0] || gl.isContextLost()) return;
      if (imgs.length === 1) return upload(part, imgs[0]);
      // the face's layers painted over the skin in the game's order, each stretched to the skin's size; a hair's
      // base over the Sim's bare scalp (a plain colour, smaller than the hair's texture) at the hair's own size
      if (part.kind === "hair") {
        const w = Math.max(...imgs.map(m => m?.w || 0)), h = Math.max(...imgs.map(m => m?.h || 0));
        imgs = [{w, h, rgba: new Uint8Array(w * h * 4)}, ...imgs];
      }
      upload(part, f3dLayers(imgs));
    }).then(() => { if (part === face && !again) onReady?.(); }));
  };
  // Expressions: each point of the face moves by up to 4 of the game's blend shapes, as much as the expression
  // sets each (only the adult-style face rig: its "faceblends" and teeth; toddlers keep a resting face).
  // Only the points move: the face's meshes carry no blend-shape normal moves (the game's "normdelta"), so the
  // game shades an expression with the face's own normals, as here.
  // A Sim's full beard or moustache (a mesh of its own, like hair) has the same shapes, so it moves with the face.
  const rigs = parts.filter(pt => pt.morph).map(pt => ({pt, idx: Uint8Array.from(atob(pt.morph.idx), ch => ch.charCodeAt(0)),
                             d: new Float32Array(bytes(pt.morph.d)), names: pt.morph.names, groups: pt.morph.groups,
                             base: pt.pos.slice()}));
  let stillPose = null;   // (the chosen expression, for when a face animation stops)
  const express = pose => {
    // (7.80) worked out even while the graphics card is lost: it goes back on with everything else when restored
    stillPose = pose;
    for (const rig of rigs) {
      const w = rig.names.map((n, k) => pose && /^(faceblends|topteethblends|botteethblends)$/.test(rig.groups[k]) ? pose[n] || 0 : 0);
      const p = rig.base.slice();
      if (pose) for (let v = 0; v < p.length / 3; v++) for (let s = 0; s < 4; s++) {
        const k = w[rig.idx[4 * v + s]];
        if (k) for (let c = 0; c < 3; c++) p[3 * v + c] += k * rig.d[12 * v + 3 * s + c];
      }
      rig.pt.src = p;   // (an animation moves these each frame)
      if (!playing) { rig.pt.out = rig.pt.nout = null; gl.bindBuffer(gl.ARRAY_BUFFER, rig.pt.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, p); }   // (no posed copy shown now: toCard)
    }
    if (playing) playing.last = -1;   // redrawn with the new expression next frame
  };
  // An animation (face3d.anim_frames: every bone's place in the room, ANIM_FPS frames a second), played on the meshes
  // sent at rest with their bone data: each frame, each point goes into its bones by the mesh's bind pose and out to
  // where they are now, mixed by its weights (the same as face3d.pose_mesh), and the picture is drawn again.
  let playing = null;
  const qmul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
  const qrot = (q, v) => {
    const [x, y, z, w] = q, tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]);
    return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)];
  };
  const pose = (pt, bones) => {
    const sk = pt.skin, n = pt.pos.length / 3, J = sk.joints, mats = new Float32Array(256 * 12), have = new Uint8Array(256);
    for (let b = 0; b < 256 && 7 * b + 6 < J.length; b++) {
      const W = bones[b]; if (!W) continue;
      const bq = [J[7 * b], J[7 * b + 1], J[7 * b + 2], J[7 * b + 3]], q = qmul(W.q, bq), t = qrot(W.q, [J[7 * b + 4], J[7 * b + 5], J[7 * b + 6]]);
      const [x, y, z, w] = q, o = 12 * b;
      mats.set([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), t[0] + W.t[0],
                2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), t[1] + W.t[1],
                2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), t[2] + W.t[2]], o);
      have[b] = 1;
    }
    const src = pt.src || pt.pos, nsrc = pt.nor, out = pt.out || (pt.out = new Float32Array(src.length)), nout = pt.nout || (pt.nout = new Float32Array(src.length));
    for (let v = 0; v < n; v++) {
      let px = 0, py = 0, pz = 0, nx = 0, ny = 0, nz = 0, tot = 0;
      const x = src[3 * v], y = src[3 * v + 1], z = src[3 * v + 2], a = nsrc[3 * v], bb = nsrc[3 * v + 1], c = nsrc[3 * v + 2];
      for (let s = 0; s < 4; s++) {
        const w = sk.w[4 * v + s], b = sk.idx[4 * v + s];
        if (!w || !have[b]) continue;
        const o = 12 * b;
        px += w * (mats[o] * x + mats[o + 1] * y + mats[o + 2] * z + mats[o + 3]);
        py += w * (mats[o + 4] * x + mats[o + 5] * y + mats[o + 6] * z + mats[o + 7]);
        pz += w * (mats[o + 8] * x + mats[o + 9] * y + mats[o + 10] * z + mats[o + 11]);
        nx += w * (mats[o] * a + mats[o + 1] * bb + mats[o + 2] * c);
        ny += w * (mats[o + 4] * a + mats[o + 5] * bb + mats[o + 6] * c);
        nz += w * (mats[o + 8] * a + mats[o + 9] * bb + mats[o + 10] * c);
        tot += w;
      }
      if (tot > 0) { out[3 * v] = px / tot; out[3 * v + 1] = py / tot; out[3 * v + 2] = pz / tot; const l = Math.hypot(nx, ny, nz), k = l > 1e-4 ? Math.hypot(a, bb, c) / l : 0; nout[3 * v] = k ? nx * k : a; nout[3 * v + 1] = k ? ny * k : bb; nout[3 * v + 2] = k ? nz * k : c; }   // (8.58, item 136: at its own length, or a bent joint is drawn darker)
      else { out[3 * v] = x; out[3 * v + 1] = y; out[3 * v + 2] = z; nout[3 * v] = a; nout[3 * v + 1] = bb; nout[3 * v + 2] = c; }
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, pt.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, out);
    gl.bindBuffer(gl.ARRAY_BUFFER, pt.n); gl.bufferSubData(gl.ARRAY_BUFFER, 0, nout);
  };
  // One loop plays a body animation (the meshes moved by their bones), a face animation (the face's blend shapes:
  // face3d.morph_frames), or both. A body animation's own face plays with it unless a face animation is chosen,
  // which then takes the face over. Between the game's frames (30 a second) everything is blended smoothly, so the
  // picture changes at the screen's own rate (60 a second on most screens).
  let bodyAnim = null, faceAnim = null;
  const decodeMorph = m => m && {names: m.names, data: new Float32Array(bytes(m.data))};
  const morphAt = (m, frames, at) => {
    const f0 = Math.floor(at) % frames, f1 = (f0 + 1) % frames, a = at - Math.floor(at), n = m.names.length, out = {};
    m.names.forEach((name, k) => { out[name] = m.data[f0 * n + k] * (1 - a) + m.data[f1 * n + k] * a; });
    return out;
  };
  const faceTo = weights => {   // the face's points with these blend shape weights (as express does)
    for (const rig of rigs) {
      const w = rig.names.map((n, k) => /^(faceblends|topteethblends|botteethblends)$/.test(rig.groups[k]) ? weights[n] || 0 : 0);
      const p = rig.base.slice();
      for (let v = 0; v < p.length / 3; v++) for (let s = 0; s < 4; s++) {
        const k = w[rig.idx[4 * v + s]];
        if (k) for (let c = 0; c < 3; c++) p[3 * v + c] += k * rig.d[12 * v + 3 * s + c];
      }
      rig.pt.src = p;
      if (!bodyAnim || !rig.pt.skin) { rig.pt.out = rig.pt.nout = null; gl.bindBuffer(gl.ARRAY_BUFFER, rig.pt.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, p); }
    }
  };
  const loop = (at = 0) => {
    if (playing) return;
    const me = playing = {last: -1, t0: performance.now() - at, away: 0, seen: performance.now()};
    const tick = now => {
      if (playing !== me || gl.isContextLost()) return;
      if (document.hidden) { me.away += now - me.seen; me.seen = now; me.raf = setTimeout(() => requestAnimationFrame(tick), 250); return; }
      me.seen = now;
      let ms = now - me.t0 - me.away;
      if (ms < 0) ms = 0;   // (1.06: the first frame's time can come before t0, which would read before frame 0)
      if (ms !== me.last) {
        me.last = ms;
        // (Studio 1.04) a one-off plays once and holds its last frame, as the game does; a loop goes round
        const bodyAt = bodyAnim && (bodyAnim.once ? Math.min(ms * bodyAnim.fps / 1000, bodyAnim.frames - 1) : (ms * bodyAnim.fps / 1000) % bodyAnim.frames);
        if (faceAnim) faceTo(morphAt(faceAnim.morph, faceAnim.frames, (ms * faceAnim.fps / 1000) % faceAnim.frames));
        else if (bodyAnim?.morph) faceTo(morphAt(bodyAnim.morph, bodyAnim.frames, bodyAt));
        if (bodyAnim) {
          let bones = bodyAnim.bonesAt(bodyAt);
          // (Studio 1.04) faded in from the pose shown before over the game's 233 ms (F3D_FADE)
          if (bodyAnim.from && ms < bodyAnim.fadeMs) bones = F3D_FADE.blend(bodyAnim.from, bones, ms / bodyAnim.fadeMs, bodyAnim.tree);
          bodyAnim.shown = bones;
          for (const pt of bodyAnim.skinned) pose(pt, bones);
        }
        view.draw(view.yaw, view.tilt, view.zoom, view.lift);
      }
      me.raf = requestAnimationFrame(tick);
    };
    me.raf = requestAnimationFrame(tick);
  };
  const halt = () => { if (playing) { cancelAnimationFrame(playing.raf); clearTimeout(playing.raf); } playing = null; };
  // a body animation (face3d.anim_frames) on the meshes sent at rest with their bone data; from: what shown() gave
  // (another animation's moment), to fade in from
  const play = (anim, from = null, at = 0) => {
    halt();
    bodyAnim = null;
    const data = new Float32Array(bytes(anim.data)), nb = anim.bones.length, skinned = parts.filter(pt => pt.skin);
    if (!skinned.length || !anim.frames) { if (!faceAnim) halt(); return false; }
    const bonesAt = at => {
      const f0 = Math.floor(at) % anim.frames, f1 = (f0 + 1) % anim.frames, a = at - Math.floor(at), bones = [];
      anim.bones.forEach((b, k) => {
        const o = 7 * (f0 * nb + k), p = 7 * (f1 * nb + k);
        const dot = data[o] * data[p] + data[o + 1] * data[p + 1] + data[o + 2] * data[p + 2] + data[o + 3] * data[p + 3], sg = dot < 0 ? -1 : 1;
        const q = [0, 1, 2, 3].map(c => data[o + c] * (1 - a) + sg * data[p + c] * a), len = Math.hypot(...q) || 1;
        bones[b] = {q: q.map(c => c / len), t: [4, 5, 6].map(c => data[o + c] * (1 - a) + data[p + c] * a)};
      });
      return bones;
    };
    bodyAnim = {fps: anim.fps, frames: anim.frames, bonesAt, skinned, morph: decodeMorph(anim.morph), once: anim.loop === false,
                tree: F3D_FADE.treeOf(anim), from: from?.bones || null, fadeMs: F3D_FADE.fadeMs(anim.frames * 1000 / anim.fps), shown: null, src: anim};
    loop(at);
    return true;
  };
  // the body animation's moment on screen now (for the next one to fade in from), or null
  const shown = () => bodyAnim?.shown ? {bones: bodyAnim.shown} : null;
  // (1.06) how far into which animation it is, so the view made again (a redraw) carries on rather than starting over
  const playedAt = () => bodyAnim && playing ? {anim: bodyAnim.src, ms: performance.now() - playing.t0 - playing.away} : null;
  // a face animation (face3d.FACE_ANIMS: {fps, frames, names, data}); null stops it (the body's own face, or the
  // chosen expression, comes back)
  const playFace = fa => {
    faceAnim = fa && fa.frames ? {fps: fa.fps, frames: fa.frames, morph: decodeMorph(fa)} : null;
    if (faceAnim) return loop();
    if (!bodyAnim) { halt(); express(stillPose); view.draw(view.yaw, view.tilt, view.zoom, view.lift); }
  };
  const stop = () => { halt(); bodyAnim = null; faceAnim = null; };
  const view = {yaw: 0, tilt: 0, zoom: 1, lift: 0, range, gl, express, play, playFace, stop, shown, playedAt, get loaded() { return Promise.all(loads); },
    draw(yaw, tilt = 0, zoom = 1, lift = 0) {
    Object.assign(view, {yaw, tilt, zoom, lift});
    if (gl.isContextLost()) return;
    yaw += look.yaw || 0;   // (Create-a-Sim's camera stands a little to the Sim's left)
    // a dark backdrop, as the game's own portraits have: hair strands are drawn see-through at their edges, as
    // in the game, and over a light background the gaps between them showed as light streaks
    gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(0.122, 0.137, 0.157, 1);
    gl.enable(gl.DEPTH_TEST); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniform4fv(loc.frame, [cx, cz + lift, s * zoom, canvas.width / canvas.height]);
    gl.uniform1f(loc.dist, look.dist || 3.3868);
    gl.uniform3fv(loc.L, lightL); gl.uniform3fv(loc.K, lightK);
    gl.uniform4f(loc.rot, Math.cos(yaw), Math.sin(yaw), Math.cos(tilt), Math.sin(tilt));
    parts.forEach(pt => {
      if (!pt.tex) return;
      gl.bindTexture(gl.TEXTURE_2D, pt.tex);
      gl.uniform1f(loc.gain, pt.light);
      for (const [a, b, size] of [[loc.p, pt.p, 3], [loc.t, pt.t, 2], [loc.n, pt.n, 3]]) {
        gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, size, gl.FLOAT, false, 0, 0);
      }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pt.i);
      // the hair's solid base (its first `solid` indices) like skin; its solid parts with an alpha test, their
      // see-through pixels left out; then its see-through layers in order, inner first, each blended over what's
      // behind it by its own transparency (back faces first, then front ones), as the game draws its "blend"
      // hair materials
      const solid = pt.kind === "hair" ? Math.min(pt.solid ?? 0, pt.count) : pt.count;
      gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE);
      // hair lies just on the scalp: nudged towards the viewer by a hair's breadth of depth, so where the two
      // meet the scalp never flickers through (the points themselves don't move)
      if (pt.kind === "hair") { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(-1, -2); } else gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.uniform1f(loc.cut, 0.0); gl.uniform1f(loc.blend, 0.0);
      if (pt.outside) { gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); }
      if (solid) gl.drawElements(gl.TRIANGLES, solid, pt.type, 0);
      if (pt.outside) gl.disable(gl.CULL_FACE);
      const tested = pt.kind === "hair" ? pt.tested || [] : [];
      for (const [start, count, test] of tested) {
        gl.uniform1f(loc.cut, test / 255);
        gl.drawElements(gl.TRIANGLES, count, pt.type, start * pt.size);
      }
      const done = tested.reduce((m, [start, count]) => Math.max(m, start + count), solid);
      if (done < pt.count) {
        // (a mesh sent without the split: blended, cut at half transparency)
        const layers = pt.layers?.length ? pt.layers : [[done, pt.count - done, pt.solid == null ? 127 : 0]];
        gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
        gl.uniform1f(loc.blend, 1.0);
        gl.enable(gl.CULL_FACE);
        // Blended layers don't hide what's drawn after them (the game's sim materials don't write depth for a
        // "blend" material): they're laid on in order, inner first, still hidden behind the face and solid hair.
        // A stored beard's layers are the exception (a fourth value of 1): the game's "sim hair" materials write
        // depth, so hair drawn after them stays behind them. A piece marked "oneside" (all but a "none" one) is drawn on
        // the side facing the camera only, as the game culls it (its triangles facing the viewer turn
        // anticlockwise here, as in all the game's meshes).
        const sides = pt.oneside ? [gl.BACK] : [gl.FRONT, gl.BACK];
        for (const [start, count, test, depth] of layers) for (const side of sides) {
          gl.depthMask(!!depth);
          gl.uniform1f(loc.cut, (test || 0) / 255);
          gl.cullFace(side);
          gl.drawElements(gl.TRIANGLES, count, pt.type, start * pt.size);
        }
        gl.depthMask(true);
        gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND);
      }
    });
  }, close() { closed = true; clearTimeout(deadTimer); stop(); gl.getExtension("WEBGL_lose_context")?.loseContext(); }};
  const textures = (again = false) => {
    texFor(face, stage.tex, again);
    for (const pt of parts) if (pt.texIds) texFor(pt, pt.texIds, again);
  };
  textures();
  // (7.80) A graphics card reset (a driver update, the card busy elsewhere, the browser short of memory) takes away
  // everything on it, and drawing just stopped. Asked to keep the picture (preventDefault), the browser gives it
  // back when it can: the programs, every part as it is now (its pose and expression) and its textures (from
  // F3D_TEX, already decoded) go on again, and it's drawn again at the same camera. A view closed on purpose
  // (close) isn't restored.
  // (7.81) The browser keeps only so many 3D pictures (about 16) and takes the oldest one's away for good when
  // there are more: it's never given back, and the picture went blank.
  // A picture still lost a moment later is made again on a fresh canvas by whoever showed it (view.onDead).
  let closed = false, deadTimer = 0;
  canvas.addEventListener("webglcontextlost", e => {
    if (closed) return;
    e.preventDefault();
    halt();   // (an animation's loop: started again when the card is back, below)
    clearTimeout(deadTimer);
    deadTimer = setTimeout(() => { if (!closed && gl.isContextLost() && f3dRevive()) view.onDead?.(); }, F3D_DEAD_WAIT);
  });
  canvas.addEventListener("webglcontextrestored", () => {
    clearTimeout(deadTimer);
    if (closed) return;
    if (parts.some(pt => pt.type === gl.UNSIGNED_INT)) gl.getExtension("OES_element_index_uint");
    setup();
    for (const pt of parts) { toCard(pt); pt.tex = null; }
    textures(true);
    if (bodyAnim || faceAnim) { halt(); loop(); }   // (one chosen while the card was lost too: its first frame found it lost)
    view.draw(view.yaw, view.tilt, view.zoom, view.lift);
    view.onRestore?.();
  });
  return view;
}
/* The bigger view: one face filling most of the window, in the same pop-up as the life-stage pictures.
   Drag to turn it (sideways and up and down), scroll or + and - to zoom, arrow keys to turn it too;
   the buttons switch between the parents and each age. */
let f3dBigView = null, bigShownKey = null;
function f3dBig(d, A, B, key) {
  F3D_LOOK = d.portrait?.lights?.length ? d.portrait : F3D_GAME_LOOK;
  const kid = d.sex === "f" ? "daughter" : "son";
  const items = [];
  const people = d.who || [A, B];   // (3D faces: everyone shown, a whole household too)
  (d.parents || []).forEach((p, i) => p && items.push({key: "p" + i, label: people[i].first, title: `${people[i].first}, ${p.pet ? "as the game saved them" : "from their saved face"}`, stage: p}));
  d.stages.forEach((s, i) => items.push({key: "k" + i, label: s.age, title: `${A.first} and ${B.first}'s ${kid} as ${aAge(s.age)}`, stage: s}));
  (d.twin?.stages || []).forEach((s, i) => items.push({key: "t" + i, label: `Twin · ${s.age}`, title: `${A.first} and ${B.first}'s possible twin as ${aAge(s.age)}`, stage: s}));
  let cur = Math.max(0, items.findIndex(x => x.key === key));
  let yaw = 0, tilt = 0, zoom = 1, lift = 0, spin = null;
  // Whole body: the same Sims with their outfits head to toe, asked for the first time it's switched on (d.fetchWhole)
  let whole = false, wholeData = null, wholeBusy = false, wholeErr = "", closed = false;
  // its body pose (face3d.STANCES): each one asked for once, then kept
  let stanceKey = "";
  const wholeBy = {};
  // an animation (face3d.ANIMS) playing on the face shown: asked for once per face, then kept; it stops on another face
  let animKey = "", animBusy = false;
  const animBy = {};
  // (Part 7) while either is fetched, the tracker's own progress when it says (the first whole body can take 15 s)
  let busyPct = null;
  const busyWatch = async () => {
    busyPct = null;
    while ((wholeBusy || animBusy) && !closed) {
      await new Promise(r => setTimeout(r, 400));
      try {
        const s = await api("/api/face3d/status");
        if (s?.progress && (wholeBusy || animBusy)) {
          busyPct = s.progress.pct;
          const box = $("#f3dBigBusy");
          if (box) box.innerHTML = progHtml(busyPct, wholeBusy ? "Loading the whole body" : "Loading the animation");
        }
      } catch { /* the bar keeps moving without a number */ }
    }
  };
  // a face animation (face3d.FACE_ANIMS), the same for every face: kept between faces and views
  let faceKey = "", faceErr = "";
  const pickT = {};   // (8.35) each menu's choice, waiting for the arrow keys to stop
  const ref = f3dRef(d);
  const draw = () => f3dBigView?.draw(yaw, whole ? 0 : tilt, zoom, whole ? lift : 0);
  // all the way round: the turn keeps going past the back (kept between -pi and pi)
  const turnBy = a => { yaw = f3dWrap(yaw + a); };
  const zoomBy = f => { zoom = Math.max(whole ? 0.8 : 0.7, Math.min(whole ? 6 : 2.5, zoom * f)); };
  // up (+) or down (-) the body by metres, never past the top of the head or the feet
  const liftBy = m => { const r = f3dBigView?.range || [0, 0], half = (r[1] - r[0]) / 2; lift = Math.max(-half, Math.min(half, lift + m)); };
  const stageOf = it => {
    if (!whole) return it.stage;
    if (animKey && animBy[`${animKey}|${it.key}`]) return animBy[`${animKey}|${it.key}`];
    const [kind, i] = [it.key[0], +it.key.slice(1)];
    return (kind === "p" ? wholeData?.parents?.[i] : kind === "t" ? wholeData?.twin?.stages?.[i] : wholeData?.stages?.[i]) || null;
  };
  const stageOfPosed = it => { const k = animKey; animKey = ""; try { return stageOf(it); } finally { animKey = k; } };
  const stopSpin = () => { if (spin) { cancelAnimationFrame(spin.raf); clearTimeout(spin.raf); } spin = null; const b = $("#f3dSpin"); if (b) b.setAttribute("aria-pressed", "false"); };
  const wears = it => {
    if (it.key[0] !== "p") return it.stage.body ? "an outfit picked from the game's" : "";
    const hair = it.stage.hair?.own, outfit = it.stage.body?.own;
    // their own hairstyle (often custom content) was saved but couldn't be drawn: say so, not just "the game's"
    const gameHair = it.stage.own_hair_missing ? "their own hairstyle couldn't be drawn here, so this one is the game's, in their hair colour"
      : "the hairstyle is one of the game's in their hair colour";
    return hair && outfit ? "their own hairstyle and outfit, as the game saved them"
      : outfit ? `their own outfit, as the game saved it (${gameHair})`
      : it.stage.own_hair_missing ? "a hairstyle and outfit picked from the game's (their own hairstyle couldn't be drawn here)"
      : hair ? "their own hairstyle, as the game saved it (the outfit is one picked from the game's)"
      : it.stage.body ? "a hairstyle and outfit picked from the game's (theirs couldn't be read)" : "";
  };
  const colours = it => it.stage.pet ? `${petKind(people[+it.key.slice(1)])}. Its own coat, as the game saved it` : [it.key[0] === "p" ? [genesText(people[+it.key.slice(1)]), people[+it.key.slice(1)].age === "Elder" ? "hair grey with age" : ""].filter(Boolean).join(" · ")
    : it.key[0] === "t" ? `${d.twin.hair} hair · ${f3dEye(d.twin.eyes)} eyes · ${(d.twin.skin_name || "tone " + d.twin.skin).toLowerCase()} skin`.replace(/^./, c => c.toUpperCase())
    : `${d.hair} hair · ${f3dEye(d.eyes)} eyes · ${(d.skin_name || "tone " + d.skin).toLowerCase()} skin`.replace(/^./, c => c.toUpperCase()),
    wears(it) ? "Wearing " + wears(it) : "",
    // in Whole body, a bottom half the tracker picked to go with a parent's own top (a child's whole outfit is picked anyway)
    whole && it.key[0] === "p" && stageOf(it)?.body?.bottom && !stageOf(it).body.own_bottom ? "The bottom half is one picked from the game's to go with the top" : ""].filter(Boolean).join(". ");
  const show = () => {
    const it = items[cur], baby = it.key[0] === "p" && isBaby(people[+it.key.slice(1)]);
    if (baby && whole) { whole = false; animKey = ""; lift = 0; }   // (plan 255: there's no whole body to show)
    $("#lbTitle").textContent = it.title;
    // (Studio 1.04) the moment of the animation on screen, for the next one of this Sim's to fade in from
    const fadeFrom = f3dBigView && bigShownKey === it.key ? f3dBigView.shown?.() : null;
    const was = f3dBigView && bigShownKey === it.key ? f3dBigView.playedAt?.() : null;   // (1.06: the same clip carries on)
    bigShownKey = it.key;
    f3dBigView?.close();
    const spinning = !!spin;
    stopSpin();
    const stage = stageOf(it);
    const posed = whole ? (wholeData && {...stageOfPosed(it)}) : null;   // (the menus: the posed face's poses and animations)
    $("#lbStages").innerHTML = `<div class="f3d-big"><div class="f3d-big-cv"><canvas id="f3dBigCv" width="264" height="320" tabindex="0" aria-label="${esc(it.title)}. ${whole ? "Drag sideways or use the left and right arrow keys to turn, up and down to move along the body" : "Drag or use the arrow keys to turn"}, plus and minus to zoom."></canvas>`
      + `<div class="f3d-big-wait" id="f3dBigWait" aria-hidden="true">${whole ? "Loading the whole body…" : "Loading the face…"}</div>`
      // (Part 7) while the whole body or an animation is fetched: what's happening, with its progress, over the picture
      + (wholeBusy || animBusy ? `<div class="f3d-big-busy" id="f3dBigBusy" role="status">${progHtml(busyPct, wholeBusy ? "Loading the whole body" : "Loading the animation")}</div>` : "") + `</div>`
      + `<div class="f3d-big-side"><section class="f3d-sec" aria-labelledby="f3dBigWho"><h4 class="f3d-glabel" id="f3dBigWho">Who</h4>`
      + (items.length > 1 ? `<div class="chips" role="group" aria-labelledby="f3dBigWho">${items.map((x, i) => `<button type="button" class="chip-btn${i === cur ? " on" : ""}" data-f3d-pick="${i}" aria-pressed="${i === cur}">${esc(x.label)}</button>`).join("")}</div>`
        + `<div class="f3d-big-tools f3d-big-steps"><button type="button" class="btn small" data-f3d-step="-1" aria-label="The face before" title="The face before (←)"${cur ? "" : " disabled"}>‹ Previous</button>`
        + `<button type="button" class="btn small" data-f3d-step="1" aria-label="The next face" title="The next face (→)"${cur < items.length - 1 ? "" : " disabled"}>Next ›</button></div>` : `<p class="hint"><b>${esc(items[0]?.label || "")}</b></p>`)
      + (colours(it) ? `<p class="f3d-big-looks">${esc(colours(it))}</p>` : "") + `</section>`
      + `<section class="f3d-sec" aria-labelledby="f3dBigTurn"><h4 class="f3d-glabel" id="f3dBigTurn">View</h4>`
      + `<div class="f3d-seg" role="group" aria-label="How much to show"><button type="button" class="chip-btn${whole ? "" : " on"}" data-f3d-show="face" aria-pressed="${!whole}">Head and shoulders</button>`
      + (d.fetchWhole ? `<button type="button" class="chip-btn${whole ? " on" : ""}" id="f3dWhole" data-f3d-show="whole" aria-pressed="${whole}" title="${baby ? "Only a baby's head is drawn here" : "Show the whole Sim, head to toe"}"${wholeBusy || baby ? " disabled" : ""}>Whole body</button>` : "") + `</div>`
      + (baby ? `<p class="hint">${BABY_HEAD}</p>` : "")
      + `<div class="f3d-big-tools"><button type="button" class="btn small sq" data-f3d-zoom="1" aria-label="Zoom in" title="Zoom in (or press +)">＋</button><button type="button" class="btn small sq" data-f3d-zoom="-1" aria-label="Zoom out" title="Zoom out (or press −)">－</button>`
      + `<button type="button" class="btn small" id="f3dBigReset" title="Back to the front, at the starting size">Starting view</button>`
      + `<button type="button" class="btn small" id="f3dSpin" aria-pressed="false" title="Turn the face slowly from side to side, as in Create-a-Sim">Turn slowly</button></div>`
      + (whole ? `<p class="hint">Drag up and down to move along the body.</p>` : "") + `</section>`
      + ((whole && posed?.stances?.length > 1) || !stage?.pet || (whole && posed?.anims?.length) ? `<section class="f3d-sec" aria-labelledby="f3dBigMove"><h4 class="f3d-glabel" id="f3dBigMove">Pose and animate</h4>`
        + (whole && posed?.stances?.length > 1 ? `<label class="f3d-field"><span>Body pose</span><select id="f3dStance"${wholeBusy || animKey ? " disabled" : ""}${animKey ? ' title="Choose None under Animation to pick a pose"' : ""}>`
          + posed.stances.map(k => `<option value="${esc(k)}"${k === (posed.stance || "stand") ? " selected" : ""}>${esc(F3D_STANCES[k] || k)}</option>`).join("") + `</select></label>` : "")
        + (whole && posed?.anims?.length ? `<label class="f3d-field"><span>Animation</span><select id="f3dAnim"${animBusy ? " disabled" : ""}><option value="">None</option>`
          + posed.anims.map(k => `<option value="${esc(k)}"${k === animKey ? " selected" : ""}>${esc(F3D_ANIMS[k] || k)}</option>`).join("") + `</select></label>`
          // (Studio 1.04) a one-off holds its last pose, as in the game: this plays it again
          + (animKey && stage?.anim?.loop === false ? `<button type="button" class="btn small" id="f3dAnimAgain" title="Play the animation again from the start">Play again</button>` : "") : "")
        + (stage?.pet ? "" : `<label class="f3d-field"><span>Face animation</span><select id="f3dFaceAnim"><option value="">Still</option>`
          + F3D_FACE_ANIMS.map(([k, t]) => `<option value="${k}"${k === faceKey ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select></label>`)
        + (!whole && d.fetchWhole && !baby ? `<p class="hint">Body poses and animations are in Whole body.</p>` : "")
        + (faceErr ? `<p class="hint" role="alert">${esc(faceErr)}</p>` : "") + `</section>` : "")
      + (wholeErr ? `<p class="hint" role="alert" style="margin:0">${esc(wholeErr)}</p>` : "")
      + `<div class="f3d-big-end">` + (ref ? `<p class="hint" style="margin:0">Real sizes is on: every face is drawn to the same scale.</p>` : "")
      + `<button type="button" class="btn small" id="f3dBigSave" title="Save this face as a picture in Windows' Downloads folder">Save picture</button>`
      + (window.Studio ? `<button type="button" class="btn small" id="f3dBigVideo" title="Put this view into one of your Studio videos">Add to my video</button>` : "") + `</div></div></div>`;
    const cv = $("#f3dBigCv");
    f3dBigView = stage ? f3dView(cv, stage, ref, () => $("#f3dBigWait")?.remove(), {whole, roomy: !!(animKey && stage.anim)}) : null;
    if (f3dBigView && animKey && stage.anim) {
      if (was?.anim === stage.anim) f3dBigView.play(stage.anim, null, was.ms);
      else f3dBigView.play(stage.anim, fadeFrom);
    }
    if (f3dBigView && faceKey && F3D_FACE_GOT.get(faceKey)) f3dBigView.playFace(F3D_FACE_GOT.get(faceKey));
    if (f3dBigView) f3dBigView.onDead = () => { if (!closed) show(); };   // (7.81) taken away for good: made again
    if (!stage) $("#f3dBigWait").textContent = "This face couldn't be shown head to toe.";
    liftBy(0);   // (a lift kept from a taller Sim is brought within this one)
    f3dBigView?.express(panel?.f3d?.expr ? d.expressions?.[panel.f3d.expr] || null : null);
    draw();
    const spinOn = () => {
      const t0 = performance.now(), y0 = yaw;
      let away = 0, last = t0;   // time spent in the background, when the spin pauses
      const me = {};
      const step = now => {
        if (spin !== me) return;
        if (document.hidden || !document.hasFocus()) {
          away += Math.max(0, now - last); last = now;
          me.raf = setTimeout(() => { if (spin === me) me.raf = requestAnimationFrame(step); }, 250); return;
        }
        last = now;
        yaw = Math.sin(Math.asin(Math.max(-1, Math.min(1, y0 / 1.2))) + (now - t0 - away) / 1600) * 1.2; draw(); me.raf = requestAnimationFrame(step);
      };
      spin = me;
      me.raf = requestAnimationFrame(step);
      $("#f3dSpin").setAttribute("aria-pressed", "true");
    };
    $("#f3dSpin").onclick = () => spin ? stopSpin() : spinOn();
    // the whole body in a body pose: asked for the first time, then kept (a pose the tracker couldn't make leaves
    // the view as it was, with the reason)
    const loadWhole = async key => {
      wholeErr = "";
      if (wholeBy[key]) { wholeData = wholeBy[key]; stanceKey = key; whole = true; return show(); }
      wholeBusy = true; busyPct = null; show(); busyWatch();
      try {
        const r = await d.fetchWhole(key);
        if (r?.error) throw new Error(r.error);
        wholeBy[key] = wholeData = r; stanceKey = key;
        if (!whole) { whole = true; zoom = 1; lift = 0; tilt = 0; }
      } catch (e) {
        wholeErr = couldnt("show the whole body", e.message || "the tracker didn't answer");   // (8.35) never "Couldn't …: couldn't …"
      }
      wholeBusy = false;
      if (!closed) show();
    };
    $("#f3dWhole") && ($("#f3dWhole").onclick = () => {
      if (whole) { whole = false; animKey = ""; wholeErr = ""; zoom = 1; lift = 0; tilt = 0; return show(); }
      zoom = 1; lift = 0; tilt = 0;
      loadWhole(stanceKey);
    });
    $("#lbStages").querySelector('[data-f3d-show="face"]').onclick = () => { if (whole) $("#f3dWhole")?.click(); };
    // (8.35) the keyboard stays on the menu, and arrowing through it asks for the pose it stops on, not each one
    const settle = (k, run) => { clearTimeout(pickT[k]); pickT[k] = setTimeout(() => { if (!closed && items[cur] === it) keepFocus(run); }, 600); };
    $("#f3dStance") && ($("#f3dStance").onchange = e => { const v = e.target.value; settle("pose", () => loadWhole(v === "stand" ? "" : v)); });
    $("#f3dFaceAnim") && ($("#f3dFaceAnim").onchange = async e => {
      faceKey = e.target.value; faceErr = "";
      if (!faceKey) { f3dBigView?.playFace(null); return; }
      const want = faceKey;
      await new Promise(r => { clearTimeout(pickT.face); pickT.face = setTimeout(r, 600); });   // (8.35) once the arrow keys stop
      if (faceKey !== want || closed) return;
      const got = await f3dFaceAnim(faceKey);
      if (got?.error || !got) { faceErr = couldnt("play the face animation", got?.error || "the tracker didn't answer"); faceKey = ""; return keepFocus(show); }
      if (faceKey === e.target.value) f3dBigView?.playFace(got);
    });
    $("#f3dAnimAgain") && ($("#f3dAnimAgain").onclick = () => { if (f3dBigView && stage?.anim) f3dBigView.play(stage.anim, f3dBigView.shown()); });
    // an animation for this face: asked for once, then kept; None goes back to the pose
    $("#f3dAnim") && ($("#f3dAnim").onchange = e => { const v = e.target.value; settle("anim", () => pickAnim(v)); });
    const pickAnim = async key => {
      const at = `${key}|${it.key}`;
      wholeErr = "";
      if (!key || animBy[at]) { animKey = key; return show(); }
      animBusy = true; busyPct = null; show(); busyWatch();
      try {
        const r = await d.fetchWhole(stanceKey, key, it.key);
        if (r?.error) throw new Error(r.error);
        const [kind, i] = [it.key[0], +it.key.slice(1)];
        const got = kind === "p" ? r.parents?.[i] : kind === "t" ? r.twin?.stages?.[i] : r.stages?.[i];
        if (!got?.anim) throw new Error("the game has no version of it for this Sim");
        animBy[at] = got; animKey = key;
      } catch (err) {
        wholeErr = couldnt("play the animation", err.message || "the tracker didn't answer");
      }
      animBusy = false;
      if (!closed) show();
    };
    if (spinning) spinOn();
    // (phase 3.4) Studio on: this view, still or moving, into one of the player's videos (videomake.js draws it)
    if ($("#f3dBigVideo")) $("#f3dBigVideo").onclick = () => f3dToVideo(cv, it.title, !!((animKey && stage?.anim) || faceKey || spinning));
    $("#f3dBigSave").onclick = () => cv.toBlob(blob => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${it.title}.png`.replace(/[^\p{L}\p{N} .'-]/gu, "");
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      toast("Saved to Windows' Downloads folder");
    });
    let drag = null;
    cv.onpointerdown = e => { stopSpin(); drag = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); };
    cv.onpointermove = e => {
      if (!drag) return;
      turnBy((e.clientX - drag[0]) * 0.008);
      // up and down: tilts the face, or in Whole body moves along the body (the Sim follows the pointer)
      if (whole) liftBy((e.clientY - drag[1]) * ((f3dBigView?.range?.[1] ?? 1) - (f3dBigView?.range?.[0] ?? 0)) / (cv.clientHeight || 320) / zoom);
      else tilt = Math.max(-0.6, Math.min(0.6, tilt + (e.clientY - drag[1]) * 0.006));
      drag = [e.clientX, e.clientY]; draw();
    };
    cv.onpointerup = cv.onpointercancel = () => { drag = null; };
    // (8.37, item 52: the wheel and keys of every 3D view, page/view_keys.js; up and down move along a whole body)
    const home = () => { stopSpin(); yaw = 0; tilt = 0; zoom = 1; lift = 0; draw(); };
    const v = {turn: a => { stopSpin(); turnBy(a); draw(); }, zoom: f => { stopSpin(); zoomBy(f); draw(); },
      tilt: a => { stopSpin(); if (whole) liftBy(-a * 1.25 / zoom); else tilt = Math.max(-0.6, Math.min(0.6, tilt + a)); draw(); },   // up the body with the up arrow
      reset: home, fit: () => { stopSpin(); tilt = 0; zoom = 1; lift = 0; draw(); }};
    cv.onwheel = e => viewWheel(e, v);
    cv.onkeydown = e => { if (viewKey(e, v)) e.stopPropagation(); };   // (F and Home are the view's here, not the page's)
    $("#lbStages").querySelectorAll("[data-f3d-pick]").forEach(b => b.onclick = () => { cur = +b.dataset.f3dPick; animKey = ""; show(); $(`[data-f3d-pick="${cur}"]`)?.focus(); });
    $("#lbStages").querySelectorAll("[data-f3d-step]").forEach(b => b.onclick = () => step(+b.dataset.f3dStep, b.dataset.f3dStep));
    $("#lbStages").querySelectorAll("[data-f3d-zoom]").forEach(b => b.onclick = () => { zoomBy(+b.dataset.f3dZoom > 0 ? 1.15 : 1 / 1.15); draw(); });
    $("#f3dBigReset").onclick = home;
  };
  // ← / → move between faces (on the face itself they turn it)
  const step = (by, again) => { const n = cur + by; if (n < 0 || n >= items.length) return; cur = n; animKey = ""; show(); (again ? $(`[data-f3d-step="${again}"]`) : null)?.focus(); };
  const keys = e => { if (e.target.id !== "f3dBigCv" && (e.key === "ArrowLeft" || e.key === "ArrowRight") && !e.target.matches("input, select, textarea")) { e.preventDefault(); step(e.key === "ArrowLeft" ? -1 : 1); } };
  $("#lightbox").addEventListener("keydown", keys);
  // (8.35) one sentence, the rest behind More about this
  $("#lbNote").innerHTML = `${VIEW_HINT}. <details class="more"><summary>More about this</summary>`
    + `Drag the face all the way round or up and down. Whole body shows the Sim head to toe: drag up and down to move along it, Body pose picks one of the game's poses, and Animation plays one of its animations. Away from the face, ← and → change face. Lit like the game's own portraits.</details>`;
  lbCleanup = () => { closed = true; Object.values(pickT).forEach(clearTimeout); stopSpin(); f3dBigView?.close(); f3dBigView = null; $("#lightbox").removeEventListener("keydown", keys); };
  showLightbox();
  show();
}
/* "Who they might take after": for each likely look (hair + eyes, with its chance), the relatives who
   share that look, nearest family first, shown at every life stage the tracker has a picture of.
   Real portraits from the save; the game builds the face itself, so this is a family resemblance. */
function lookalikesHtml(A, B) {
  const sims = simsByGuid(), hair = odds(A, B, "hair"), eyes = odds(A, B, "eyes");
  if (!hair.length || !eyes.length) return "";
  const looks = [];
  for (const [h, hp] of hair) for (const [e, ep] of eyes) looks.push({h, e, p: hp * ep / 100});
  looks.sort((x, y) => y.p - x.p);
  const shown = looks.filter(x => x.p >= 10).slice(0, 4);
  // the family the child would have: themselves as parents, their parents and brothers and sisters,
  // the couple's own children, and the grandparents' parents
  const pool = new Map(), add = (x, why, rank) => { if (x && !pool.has(x.guid)) pool.set(x.guid, {x, why, rank}); };
  const ra = relatives(A, sims), rb = relatives(B, sims);
  const kids = ra.children.filter(k => rb.children.some(o => o.guid === k.guid));
  kids.forEach(k => add(k, `their child`, 0));
  add(A, "parent", 1); add(B, "parent", 1);
  for (const [p, r] of [[A, ra], [B, rb]])
    r.children.forEach(k => add(k, `${esc(p.first)}'s ${gw(k, "son", "daughter", "child")} (half-${gw(k, "brother", "sister", "sibling")})`, 1.5));
  for (const [p, r] of [[A, ra], [B, rb]]) {
    r.parents.forEach(g => add(g, `${esc(p.first)}'s ${gw(g, "father", "mother", "parent")} (grandparent)`, 2));
    r.siblings.forEach(g => add(g, `${esc(p.first)}'s ${gw(g, "brother", "sister", "sibling")} (aunt or uncle)`, 3));
    r.parents.forEach(g => relatives(g, sims).parents.forEach(gg => add(gg, `great-grandparent`, 4)));
  }
  const pics = x => (data.face_stages?.[x.guid] || []).length + (data.faces?.includes(x.guid) ? 1 : 0);
  const skins = new Set([A.genes?.skin?.[0], B.genes?.skin?.[0]]);
  const strip = x => {
    // only the pictures that exist: stages the tracker saw, plus today's portrait
    const have = new Set(data.face_stages?.[x.guid] || []);
    const stages = STAGES.filter(st => have.has(st) || (st === x.age && data.faces?.includes(x.guid)));
    if (!stages.length) return `<p class="hint" style="margin:0">No pictures of ${esc(x.first)} yet.</p>`;
    return `<div class="life-strip" role="list">` + stages.map(st => `<div role="listitem"><button type="button" data-faces="${x.guid}" title="${esc(fullName(x))} as ${aAge(st)}: see every life stage">`
      + `<img src="/api/face/${encodeURIComponent(current)}/${x.guid}${have.has(st) ? "/" + encodeURIComponent(st) : ""}.jpg?v=${data.stamp}" alt="${esc(x.first)} as ${aAge(st)}" loading="lazy">`
      + `<span class="cap" aria-hidden="true">${st}</span></button></div>`).join("") + `</div>`;
  };
  const body = shown.map(look => {
    const match = (x, needH, needE) => (!needH || x.genes?.hair?.[0] === look.h) && (!needE || x.genes?.eyes?.[0] === look.e);
    const rankOf = c => [c.rank, -pics(c.x), skins.has(c.x.genes?.skin?.[0]) ? 0 : 1];
    const sort = list => list.sort((p, q) => { const a = rankOf(p), b = rankOf(q); return a[0] - b[0] || a[2] - b[2] || a[1] - b[1]; });
    const all = [...pool.values()].filter(c => c.x.genes);
    let picks = sort(all.filter(c => match(c.x, true, true))).slice(0, 2), note = "";
    if (!picks.length) {
      picks = sort(all.filter(c => match(c.x, true, false))).slice(0, 1).concat(sort(all.filter(c => match(c.x, false, true))).slice(0, 1));
      note = picks.length ? "Nobody in the family has both, so here's who shares one of them." : "";
    }
    return `<div class="look"><div class="look-head"><span class="sw" style="background:${COLOR_SWATCH[look.h] || "var(--line)"}" aria-hidden="true"></span><b>${esc(look.h)} hair</b> ·`
      + `<span class="sw" style="background:${COLOR_SWATCH[look.e] || "var(--line)"}" aria-hidden="true"></span><b>${esc(look.e)} eyes</b><span class="pc">${Math.round(look.p)}%</span></div>`
      + (note ? `<p class="hint" style="margin:4px 0 0">${note}</p>` : "")
      + (picks.length ? picks.map(c => `<div class="lookalike"><small>Like <button class="simlink" data-open-sim="${c.x.guid}">${esc(fullName(c.x))}</button>, ${c.why}`
          + `${c.x.genes.hair[0] === look.h && c.x.genes.eyes?.[0] === look.e ? "" : c.x.genes.hair[0] === look.h ? " (same hair)" : " (same eyes)"}</small>${strip(c.x)}</div>`).join("")
        : `<p class="hint" style="margin:4px 0 0">Nobody in the family has this look yet.</p>`) + `</div>`;
  }).join("");
  return body ? `<p class="hint" style="margin-top:0">Relatives who share each likely look, with every life-stage picture the tracker has of them (click one to see it bigger). It's a family resemblance: for the face itself, see Their children in 3D above.</p>` + body : "";
}
function babyHtml(a, b) {
  const line = babyLine(a, b);
  return line ? `<div class="baby"><b>Their children's chances:</b> ${esc(line)} <button class="btn link small" data-baby-open="${a.guid},${b.guid}" style="padding:0">Their children ›</button></div>` : "";
}
let pickQ = "", matchFor = null;
function renderMatchPicker() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("heart")}</span><div class="d-title"><h2 id="dName">Find a partner</h2><p>Choose who needs a partner</p></div>` + closeBtn;
  $("#dActions").innerHTML = ""; panel.tab = "match"; setTabs(REL_TABS);
  matchFor = null;
  const singles = data.sims.filter(x => canDate(x) && !isTaken(x) && (x.first || x.last));
  const row = x => `<button class="pick-row" data-match="${x.guid}" data-name="${esc(foldText(fullName(x)))}">${faceHtml(x)}<span><b>${esc(fullName(x))}</b> ${whereTag(x)}<small>${esc([x.age, isHeir(x) ? "👑 heir" : "", x.turn_ons?.length ? "turn-ons: " + x.turn_ons.join(", ") : ""].filter(Boolean).join(" · "))}</small></span><span class="go">Find ›</span></button>`;
  const groups = new Map();
  for (const x of singles) {
    const k = whereKind(x) === "town" ? "~town" : (x.family_bin ? "~bin " : "") + x.household;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(x);
  }
  const rank = k => k === panel.near ? -1 : k === "~town" ? 2 : k.startsWith("~bin ") ? 1 : 0;
  const keys = [...groups.keys()].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  const title = k => k === "~town" ? "Townies &amp; other Sims" : k.startsWith("~bin ") ? `${esc(k.slice(5))} household (Family Bin)` : `${esc(k)} household`;
  $("#dBody").innerHTML = singles.length
    ? `<p class="hint" style="margin-top:0">Every single teen and older Sim in the neighbourhood: your households first, then the Family Bin, then townies. Choose one to see everyone they could date or marry, the turn-ons they share, and what their children could look like.</p>`
      + `<div class="search" style="margin-bottom:8px">${ic("search")}<label class="sr" for="pickQ">Find a Sim</label><input type="search" id="pickQ" placeholder="Type a name…" value="${esc(pickQ)}"></div>`
      + `<p class="hint" id="pickNone" role="status" hidden></p>`
      + keys.map(k => `<div class="pick-group"><h3 class="sec">${title(k)} <span class="count">${groups.get(k).length}</span></h3>${groups.get(k).sort((a, b) => fullName(a).localeCompare(fullName(b))).map(row).join("")}</div>`).join("")
    : data.sims.some(x => canDate(x) && (x.first || x.last)) ? `<div class="empty"><h2>Everyone's taken</h2>Every teen and adult in this neighbourhood already has a partner.</div>`
    : `<div class="empty"><h2>No teens or adults yet</h2>Once your Sims grow up to teens, they appear here.</div>`;   // (8.35)
  const filter = () => {
    const words = searchWords(pickQ);
    let all = 0;
    $("#dBody").querySelectorAll(".pick-group").forEach(g => {
      let n = 0;
      g.querySelectorAll(".pick-row").forEach(r => { const on = hitsAll(r.dataset.name, words); r.hidden = !on; n += on; });
      g.hidden = !n; all += n;
    });
    const none = $("#pickNone");
    if (none) { none.hidden = !!all; none.textContent = all ? "" : `No single Sim's name has “${pickQ.trim()}” in it. Try part of a first or last name.`; }
  };
  if ($("#pickQ")) { $("#pickQ").oninput = e => { pickQ = e.target.value; filter(); }; filter(); requestAnimationFrame(() => $("#pickQ")?.focus()); }
}
/* What the partner list shows, in the ? pop-up. */
function matchLegend(s) {   // (Part 8, P10) what the Sim is attracted to and their turn-ons are here, not above the list
  return (s.attracted_to ? `<p class="hint" data-match-attract>${esc(s.first)} is attracted to <b>${esc(s.attracted_to.toLowerCase())}</b>, from the game's attraction scores in your save. Sims who wouldn't be attracted are moved down the list.</p>` : "")
    + (s.turn_ons?.length ? `<p class="hint" data-match-turnons>${esc(s.first)}'s turn-ons: <b>${esc(s.turn_ons.join(", "))}</b>${s.turn_offs?.length ? ` · turn-off: <b>${esc(s.turn_offs.join(", "))}</b>` : ""}.</p>` : "")
    + `<p class="hint">Married and engaged Sims are left out. Bars show how ${esc(s.first)} feels about each Sim. Hair matches use each Sim's natural hair colour, so dyed hair isn't counted; skills count from 5 up.</p><details class="more"><summary>More about this</summary><p class="hint"><b>Chemistry in your game</b> is the game's own figure, read from your save, for pairs it has worked out (it shows as lightning bolts in the game's Relationships panel); for everyone else, the ✓ and ✗ lines show the game's attraction rules (signs, aspirations, personality) and the turn-on matches the tracker can see. Outfits, make-up and scent count in the game too, but aren't in the save. Baby estimates use the genes in your save and how hair and eye colours have passed down in your neighbourhoods. From your latest save.</p></details>`;
}
/* One line on why they'd match (or not), shown before Details. */
function matchSummary(s, o, hits, offs, theirs, like, likeBack, shared) {
  const bits = [];
  if (like === false || likeBack === false) bits.push("Not attracted");
  if (hits.length) bits.push(`${hits.length} of ${s.first}'s turn-ons`);
  if (theirs.length) bits.push(`${s.first} has ${theirs.length} of theirs`);
  if (offs.length) bits.push(`${offs.length} turn-off`);
  if (shared.length) bits.push(`${shared.length} shared interest${shared.length === 1 ? "" : "s"}`);
  const chem = chemOf(s.guid, o.guid);
  if (chem) bits.push(chem.kind === "pos" ? "Chemistry in your game" : "No chemistry in your game");
  return bits.join(" · ") || "Nothing in common yet";
}
function renderMatchPanel() {
  if (!panel.guid) return renderMatchPicker();
  const s = simsByGuid().get(panel.guid);
  if (!s) return closePanel(true);
  $("#dHead").innerHTML = faceHtml(s) + `<div class="d-title"><h2 id="dName">A partner for ${esc(s.first || fullName(s))}</h2><p>${esc(whereText(s))} · single Sims ${esc(s.first)} could date or marry</p></div>` + closeBtn;
  $("#dActions").innerHTML = `<button class="btn small" data-open-sim="${s.guid}">${esc(s.first || "This Sim")}'s page</button><button class="btn small" data-match-pick>Choose someone else</button>`;
  panel.tab = "match"; setTabs(REL_TABS);
  // (231) who's shown starts afresh for each Sim: the last one's choices could leave nobody. (448) The order is kept.
  if (matchFor !== s.guid) { matchFor = s.guid; matchPrefs = {sort: matchPrefs.sort || "best", gender: "any", where: "all", turnOns: false}; }
  if (!canDate(s)) { $("#dBody").innerHTML = `<div class="empty"><h2>Not old enough yet</h2>Teens can date teens, and young adults and older can date each other.</div>`; return; }
  const kin = closeFamily(s.guid);
  const teen = s.age === "Teen";
  let kinCount = 0;
  const pool = data.sims.filter(o => {
    if (o.guid === s.guid || !canDate(o) || !(o.first || o.last) || isTaken(o)) return false;
    if (teen !== (o.age === "Teen")) return false;
    if (kin.has(o.guid)) { kinCount++; return false; }
    return true;
  });
  const shown = pool.filter(o => (matchPrefs.gender === "any" || o.gender === matchPrefs.gender)
    && (matchPrefs.where === "all" || (matchPrefs.where === "hh" ? o.playable : !o.playable)));
  const scored0 = shown.map(o => {
    const r = relOf(s.guid, o.guid), back = relOf(o.guid, s.guid), fl = (r?.[4] || 0) | (back?.[4] || 0);
    const hits = turnHits(s.turn_ons, o), offs = turnHits(s.turn_offs, o), theirs = turnHits(o.turn_ons, s);
    const chem = chemOf(s.guid, o.guid), rules = attractFactors(s, o).reduce((n, x) => n + x.v, 0);
    const like = likesGender(s, o), likeBack = likesGender(o, s), shared = sharedInterests(s, o);
    return {o, r, back, hits, offs, theirs, like, likeBack, shared, score: (fl & (REL.love | REL.crush) ? 1000 : 0) + (chem ? (chem.kind === "pos" ? 300 : -300) : 0)
      + (like === false ? -400 : 0) + (likeBack === false ? -400 : 0) + shared.length * 10
      + (hits.length + theirs.length - offs.length) * 40 + rules * 15 + (r?.[3] || 0) + (o.playable ? 5 : 0)};
  });
  const sortBy = matchPrefs.sort || "best", likes = x => (x.r?.[3] || 0) + ((((x.r?.[4] || 0) | (x.back?.[4] || 0)) & (REL.love | REL.crush)) ? 1000 : 0);
  const scored = scored0.filter(x => !matchPrefs.turnOns || x.hits.length || x.theirs.length)
    .sort(sortBy === "name" ? (a, b) => fullName(a.o).localeCompare(fullName(b.o))
      : sortBy === "likes" ? (a, b) => likes(b) - likes(a) || b.score - a.score
      : (a, b) => b.score - a.score || fullName(a.o).localeCompare(fullName(b.o)));
  const LIMIT = 60;
  const sel = (id, val, opts) => `<select id="${id}">${opts.map(([v, l]) => opt(v, l, v === val)).join("")}</select>`;
  $("#dBody").innerHTML = `<div class="match-filters">`
    + `<label>Show ${sel("mGender", matchPrefs.gender, [["any", "everyone"], ["Female", "women"], ["Male", "men"]])}</label>`
    + `<label>from ${sel("mWhere", matchPrefs.where, [["all", "everywhere (households and townies)"], ["hh", "your households only"], ["town", "townies only"]])}</label>`
    + `<label>Sort by ${sel("mSort", sortBy, [["best", "best match"], ["likes", "already likes them"], ["name", "name"]])}</label>`
    + `<label class="switch"><input type="checkbox" id="mTurnOns" ${matchPrefs.turnOns ? "checked" : ""}> Only turn-on matches</label>`
    + `<details class="menu help-pop"><summary class="btn small" aria-label="What the list shows, and ${esc(s.first)}'s turn-ons" title="What the list shows, and ${esc(s.first)}'s turn-ons">?</summary><div class="menu-panel menu-right match-legend">${matchLegend(s)}</div></details></div>`
    + `<p class="hint" style="margin-top:0">${matchPrefs.turnOns ? `${scored.length} of ${shown.length} single Sims share a turn-on` : `${shown.length} single ${shown.length === 1 ? "Sim" : "Sims"}`}${kinCount ? ` · ${kinCount} close relative${kinCount === 1 ? "" : "s"} left out (up to cousins)` : ""}.${sortBy === "name" ? "" : sortBy === "best" ? " The best matches come first: love, attraction and turn-ons count most." : ` Sims ${esc(s.first)} already likes come first.`}</p>`
    + (scored.length ? scored.slice(0, LIMIT).map(({o, r, back, hits, offs, theirs, like, likeBack, shared}) => {
        const tags = relTags(r, back, s, o), kin = kinship(s, o);
        if (kin) tags.push(`${esc(s.first)}'s ${esc(kin)}`);
        const about = [o.age, o.aspiration && o.aspiration + " aspiration", o.zodiac, o.job && o.job !== "Retired" ? o.job : ""].filter(Boolean);
        return `<div class="rel-row">${faceHtml(o)}<div class="who2"><button class="simlink" data-open-sim="${o.guid}">${esc(fullName(o))}</button> ${whereTag(o)}`
          + (o.partner && !tags.includes("Going steady") ? ` <span class="tag grey">going steady</span>` : "")   // (8.35) not said twice
          + `<small>${esc(about.join(" · "))}${tags.length ? "<br>" + tags.join(" · ") : ""}</small>`
          + `<small class="chem">${esc(matchSummary(s, o, hits, offs, theirs, like, likeBack, shared))}</small>`
          + `<details class="rel-more"><summary>Details</summary>`
          + (hits.length || offs.length || theirs.length ? `<small class="chem">${hits.length ? `✓ Has ${esc(s.first)}'s turn-ons: ${esc(hits.join(", "))}` : ""}${theirs.length ? `${hits.length ? " · " : ""}✓ ${esc(s.first)} has their turn-ons: ${esc(theirs.join(", "))}` : ""}${offs.length ? `${hits.length || theirs.length ? " · " : ""}<span class="off">✗ Has ${esc(s.first)}'s turn-off: ${esc(offs.join(", "))}</span>` : ""}</small>` : "")
          + factorsHtml(s, o)
          + (like === false || likeBack === false ? `<small class="chem"><span class="off">✗ ${like === false ? `${esc(s.first)} is attracted to ${esc(s.attracted_to.toLowerCase())}` : ""}${like === false && likeBack === false ? " · " : ""}${likeBack === false ? `${esc(o.first)} is attracted to ${esc(o.attracted_to.toLowerCase())}` : ""}</span></small>` : "")
          + (shared.length ? `<small>Both like talking about ${esc(shared.join(", "))}</small>` : "")
          + (o.turn_ons?.length ? `<small>Their turn-ons: ${esc(o.turn_ons.join(", "))}</small>` : "")
          + babyHtml(s, o) + `</details></div>`
          + (r ? `<div class="meters">${meterHtml("Daily", r[2])}${meterHtml("Lifetime", r[3])}</div>` : `<div class="meters hint" style="margin:0">Haven't met</div>`) + `</div>`;
      }).join("") + (scored.length > LIMIT ? `<p class="hint">And ${scored.length - LIMIT} more. Narrow it down with the choices above.</p>` : "")
      : `<div class="empty"><h2>Nobody to show</h2>${pool.length ? `${pool.length === 1 ? "One single Sim is" : `${pool.length} single Sims are`} hidden by the choices above. <button class="btn small" type="button" data-match-all>Show everyone</button>`
        : "There's no single Sim of the right age here. You can make new Sims in the game, or move one in."}</div>`);
  const all = $("#dBody [data-match-all]");
  if (all) all.onclick = () => { matchFor = null; renderPanel(); $("#mGender")?.focus(); };
  const save = () => { store.set("matchPrefs", matchPrefs); keepFocus(renderPanel); };
  $("#mSort").onchange = e => { matchPrefs.sort = e.target.value; save(); };
  $("#mTurnOns").onchange = e => { matchPrefs.turnOns = e.target.checked; save(); };
  $("#mGender").onchange = e => { matchPrefs.gender = e.target.value; save(); };
  $("#mWhere").onchange = e => { matchPrefs.where = e.target.value; save(); };
}

