/* Sims 2 Tracker Studio (0.35): MediaPipe's pose model in a worker, so finding people in a video runs off the page
   (the page stays responsive) and several close looks run at once, one worker each. (49) And its other models, for
   photos and for a copied dance's hands and face (scene/photo_sim.js, mpAside): {id, op: "make", kind, options}, then
   {id, op: "run", fn ("detect" or "segment"), bmp}, answered {id, got}: MediaPipe's own answer, a cut-out as {mask, width, height}.
   Messages in for the pose model: {id, op: "init", mode, numPoses, heavy} then {id, op: "detect", bmp (an ImageBitmap, handed over),
   ts (a time in ms, VIDEO mode only)}. Out: {id, err} or {id, ok} or {id, img, world}: per person, 33 points
   [x, y, z, visibility] in the picture (0 to 1) and in metres. */
"use strict";
let model = null;
async function library() {
  // (the model's loader is a plain script, which a module worker can't importScripts: imported as a module with a
  // CommonJS-style catch for what it exports, then handed over as the global the bundle looks for; custom_dbg is a
  // hook the model calls that the page version gets from its own global scope)
  self.module = {exports: {}}; self.exports = self.module.exports;
  await import("/studio/lib/vision_wasm_internal.js");
  self.ModuleFactory = self.module.exports; self.importScripts = () => {}; self.custom_dbg = () => {};
  return import("/studio/lib/vision_bundle.mjs");
}
const WASM = {wasmLoaderPath: "/studio/lib/vision_wasm_internal.js", wasmBinaryPath: "/studio/lib/vision_wasm_internal.wasm"};
async function start(mode, numPoses, heavy) {
  model = await (await library()).PoseLandmarker.createFromOptions(WASM,
    {baseOptions: {modelAssetPath: `/studio/lib/pose_landmarker_${heavy ? "heavy" : "full"}.task`, delegate: "CPU"}, runningMode: mode, numPoses,
     minPoseDetectionConfidence: 0.3, minPosePresenceConfidence: 0.3, minTrackingConfidence: 0.3});   // (as scene.js's poseModel)
}
const ANSWERS = ["landmarks", "worldLandmarks", "faceLandmarks", "faceBlendshapes", "facialTransformationMatrixes"];   // (what the page reads: the rest can't all be posted)
function run(fn, bmp) {
  if (fn !== "segment") { const r = model.detect(bmp); return Object.fromEntries(ANSWERS.filter(k => r[k]).map(k => [k, r[k]])); }
  const r = model.segment(bmp), mk = r.categoryMask;
  try { return mk ? {mask: mk.getAsUint8Array().slice(), width: mk.width, height: mk.height} : {}; } finally { mk?.close?.(); r.close?.(); }
}
const flat = list => (list || []).map(L => L.map(q => [q.x, q.y, q.z, q.visibility ?? 1]));
onmessage = async e => {
  const {id, op} = e.data || {};
  try {
    if (op === "init") { await start(e.data.mode, e.data.numPoses, e.data.heavy); postMessage({id, ok: true}); return; }
    if (op === "make") { model = await (await library())[e.data.kind].createFromOptions(WASM, e.data.options); postMessage({id, ok: true}); return; }
    if (op === "run") {
      let got;
      try { got = run(e.data.fn, e.data.bmp); } finally { e.data.bmp.close?.(); }
      postMessage({id, got});
      return;
    }
    if (op === "detect") {
      const bmp = e.data.bmp;
      let r;
      try { r = e.data.ts === undefined ? model.detect(bmp) : model.detectForVideo(bmp, e.data.ts); }
      finally { bmp.close?.(); }   // (0.74: let go even when detecting fails)
      postMessage({id, img: flat(r.landmarks), world: flat(r.worldLandmarks)});
      return;
    }
    postMessage({id, err: "unknown request"});
  } catch (err) {   // (2054: MediaPipe's own words mean nothing to a player)
    console.warn("MediaPipe in a worker:", err);
    postMessage({id, err: `the part that reads faces and bodies ${op === "init" || op === "make" ? "didn't start" : "stopped"}. Press F5 to load the page again`});
  }
};
