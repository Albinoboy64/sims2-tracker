/* Sims 2 Tracker Studio (0.35): MediaPipe's pose model in a worker, so finding people in a video runs off the page
   (the page stays responsive) and several close looks run at once, one worker each. scene.js starts these only for
   Copy movement's tracking; anything else stays on the page.
   Messages in: {id, op: "init", mode, numPoses, heavy} then {id, op: "detect", bmp (an ImageBitmap, handed over),
   ts (a time in ms, VIDEO mode only)}. Out: {id, err} or {id, ok} or {id, img, world}: per person, 33 points
   [x, y, z, visibility] in the picture (0 to 1) and in metres. */
"use strict";
let model = null;
async function start(mode, numPoses, heavy) {
  // (the model's loader is a plain script, which a module worker can't importScripts: imported as a module with a
  // CommonJS-style catch for what it exports, then handed over as the global the bundle looks for; custom_dbg is a
  // hook the model calls that the page version gets from its own global scope)
  self.module = {exports: {}}; self.exports = self.module.exports;
  await import("/studio/mp/vision_wasm_internal.js");
  self.ModuleFactory = self.module.exports; self.importScripts = () => {}; self.custom_dbg = () => {};
  const {PoseLandmarker} = await import("/studio/mp/vision_bundle.mjs");
  model = await PoseLandmarker.createFromOptions({wasmLoaderPath: "/studio/mp/vision_wasm_internal.js", wasmBinaryPath: "/studio/mp/vision_wasm_internal.wasm"},
    {baseOptions: {modelAssetPath: `/studio/mp/pose_landmarker_${heavy ? "heavy" : "full"}.task`, delegate: "CPU"}, runningMode: mode, numPoses,
     minPoseDetectionConfidence: 0.3, minPosePresenceConfidence: 0.3, minTrackingConfidence: 0.3});   // (as scene.js's poseModel)
}
const flat = list => (list || []).map(L => L.map(q => [q.x, q.y, q.z, q.visibility ?? 1]));
onmessage = async e => {
  const {id, op} = e.data || {};
  try {
    if (op === "init") { await start(e.data.mode, e.data.numPoses, e.data.heavy); postMessage({id, ok: true}); return; }
    if (op === "detect") {
      const bmp = e.data.bmp;
      let r;
      try { r = e.data.ts === undefined ? model.detect(bmp) : model.detectForVideo(bmp, e.data.ts); }
      finally { bmp.close?.(); }   // (0.74: let go even when detecting fails)
      postMessage({id, img: flat(r.landmarks), world: flat(r.worldLandmarks)});
      return;
    }
    postMessage({id, err: "unknown request"});
  } catch (err) { postMessage({id, err: String(err?.message || err)}); }
};
